import os
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Protocol

import httpx


class ToolAPIClient(Protocol):
    def request(self, method: str, path: str, **kwargs) -> httpx.Response: ...


_active_client: ContextVar[ToolAPIClient | None] = ContextVar("smartops_api_client", default=None)


def api_base_url() -> str:
    return os.getenv("API_BASE_URL") or os.getenv("MOCK_API_BASE_URL") or "http://localhost:8000"


@contextmanager
def use_api_client(client: ToolAPIClient | None):
    context_token = _active_client.set(client)
    try:
        yield
    finally:
        _active_client.reset(context_token)


def api_request(method: str, path: str, **kwargs) -> httpx.Response:
    client = _active_client.get()
    if client is None:
        response = httpx.request(method, f"{api_base_url().rstrip('/')}{path}", timeout=5, **kwargs)
    else:
        response = client.request(method, path, **kwargs)
    if response.status_code == 401:
        raise RuntimeError("Your SmartOps session is missing or expired. Sign in again.")
    return response
