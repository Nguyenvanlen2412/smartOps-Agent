from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from functools import partial
from typing import TYPE_CHECKING, Annotated

import httpx
from anyio import Lock, from_thread, to_thread
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlmodel import Session
from starlette.concurrency import run_in_threadpool

from agent.order_confirmation import collect_order_previews
from mock_api.auth import Principal, bearer_scheme, get_current_user
from mock_api.database import get_db
from mock_api.models import Role
from mock_api.routers.orders import OrderActionPreview

if TYPE_CHECKING:
    from agent.agent import SmartOpsAgent


router = APIRouter(tags=["Chat"])
logger = logging.getLogger(__name__)

BearerCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
DatabaseSession = Annotated[Session, Depends(get_db)]


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)]


class ChatResponse(BaseModel):
    reply: str
    order_previews: list[OrderActionPreview]


@dataclass
class ChatSession:
    expires_at: int
    role: Role
    lock: Lock = field(default_factory=Lock)
    agent: SmartOpsAgent | None = None


class InternalToolClient:
    """Let synchronous tools call the same ASGI app from the agent worker."""

    def __init__(self, client: httpx.AsyncClient):
        self.client = client

    def request(self, method: str, path: str, **kwargs) -> httpx.Response:
        return from_thread.run(partial(self.client.request, method, path, **kwargs))


def _authenticate(credentials: BearerCredentials, db: DatabaseSession) -> Principal:
    # Release the DB connection before waiting on Gemini or running API tools.
    with db:
        return get_current_user(credentials, db)


def _run_turn(conversation: ChatSession, message: str, client: InternalToolClient) -> ChatResponse:
    from agent.agent import SmartOpsAgent

    if conversation.agent is None:
        conversation.agent = SmartOpsAgent(role=conversation.role, verbose=False)
    with collect_order_previews() as previews:
        reply = conversation.agent.invoke(message, api_client=client)
    return ChatResponse(reply=reply, order_previews=previews)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    response: Response,
    actor: Annotated[Principal, Depends(_authenticate)],
    credentials: BearerCredentials,
    db: DatabaseSession,
) -> ChatResponse:
    conversations: dict[str, ChatSession] = request.app.state.chat_sessions
    now = int(time.time())
    for session_id in [key for key, value in conversations.items() if value.expires_at <= now]:
        del conversations[session_id]
    conversation = conversations.get(actor.session_id)
    if conversation is None:
        conversation = ChatSession(expires_at=actor.expires_at, role=actor.role)
        conversations[actor.session_id] = conversation

    assert credentials is not None  # The authentication dependency has verified the bearer token.
    async with conversation.lock:
        current_actor = await run_in_threadpool(_authenticate, credentials, db)
        if conversation.role != current_actor.role:
            conversation.agent = None
            conversation.role = current_actor.role

        transport = httpx.ASGITransport(app=request.app, raise_app_exceptions=False)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://smartops.internal",
            headers={"Authorization": f"Bearer {credentials.credentials}"},
        ) as internal_client:
            try:
                result = await to_thread.run_sync(
                    _run_turn, conversation, body.message, InternalToolClient(internal_client),
                    limiter=request.app.state.chat_workers,
                )
            except Exception as exc:
                logger.warning("Chat turn failed (%s)", type(exc).__name__)
                raise HTTPException(status_code=502, detail="The assistant could not complete this message.") from None

        await run_in_threadpool(_authenticate, credentials, db)
        response.headers["Cache-Control"] = "no-store"
        return result
