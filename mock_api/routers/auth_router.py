import secrets
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints, model_validator
from sqlalchemy import delete, text
from sqlmodel import Session, select

from mock_api.auth import (
    CurrentUser,
    DUMMY_PASSWORD_HASH,
    account_ids_for_email,
    create_access_token,
    hash_password,
    unauthorized,
    verify_password,
)
from mock_api.database import get_db
from mock_api.models import AuthAccountTable, AuthSessionTable, Role, UserTable


class AuthRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def handle_auth_request(request: Request) -> Response:
            try:
                return await handler(request)
            except RequestValidationError as exc:
                # Missing fields can cause validation errors to include the entire request body.
                errors = [
                    {key: value for key, value in error.items() if key != "input"}
                    for error in exc.errors()
                ]
                raise RequestValidationError(errors) from None

        return handle_auth_request


router = APIRouter(prefix="/auth", tags=["Authentication"], route_class=AuthRoute)


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    email: EmailStr
    password: SecretStr = Field(description="12 to 1024 characters")


class SignupResponse(BaseModel):
    user_id: str
    role: Role


class LoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=254)] | None = None
    user_id: str | None = Field(default=None, min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def validate_identifier(self):
        if (self.email is None) == (self.user_id is None):
            raise ValueError("Provide exactly one email or user ID.")
        return self


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: Role


class ChangePasswordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    current_password: SecretStr = Field(min_length=1, max_length=1024)
    new_password: SecretStr = Field(description="12 to 1024 characters")


@router.post("/signup", response_model=SignupResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, db: Session = Depends(get_db)):
    password = body.password.get_secret_value()
    if not 12 <= len(password) <= 1024:
        raise HTTPException(status_code=422, detail="Password must contain 12 to 1024 characters.")

    email = body.email.lower()
    password_hash = hash_password(password)

    # Acquire SQLite's write lock before checking for duplicates. The profile
    # and login are then created in the same transaction.
    db.exec(text("BEGIN IMMEDIATE"))
    if any(existing.strip().lower() == email for existing in db.exec(select(UserTable.email))):
        raise HTTPException(status_code=409, detail="Unable to create an account with that email.")

    while True:
        user_id = f"U{secrets.randbelow(10**9):09d}"
        if db.get(UserTable, user_id) is None:
            break

    db.add(UserTable(user_id=user_id, name=body.name, email=email))
    db.flush()
    db.add(AuthAccountTable(user_id=user_id, password_hash=password_hash, role=Role.USER))
    db.commit()
    return SignupResponse(user_id=user_id, role=Role.USER)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    account = _login_account(body, db)
    password_hash = account.password_hash if account else DUMMY_PASSWORD_HASH
    if not verify_password(body.password, password_hash) or account is None or not account.is_active:
        raise unauthorized()
    user_id = account.user_id

    # Verify the password before taking SQLite's write lock, then recheck the
    # account so a concurrent reset or disable cannot issue a stale session.
    db.rollback()
    db.exec(text("BEGIN IMMEDIATE"))
    account = _login_account(body, db)
    if (
        account is None or account.user_id != user_id or not account.is_active or account.password_hash != password_hash
        or db.get(UserTable, user_id) is None
    ):
        raise unauthorized()

    result = LoginResponse(
        access_token=create_access_token(user_id, db), user_id=user_id, role=account.role,
    )
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return result


def _login_account(body: LoginRequest, db: Session) -> AuthAccountTable | None:
    if body.email is not None:
        user_ids = account_ids_for_email(db, body.email)
        return db.get(AuthAccountTable, user_ids[0]) if len(user_ids) == 1 else None
    assert body.user_id is not None
    return db.get(AuthAccountTable, body.user_id.strip().upper())


async def _clear_chat_session(request: Request, session_id: str) -> None:
    request.app.state.chat_sessions.pop(session_id, None)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: ChangePasswordRequest,
    actor: CurrentUser,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> Response:
    new_password = body.new_password.get_secret_value()
    if not 12 <= len(new_password) <= 1024:
        raise HTTPException(status_code=422, detail="Password must contain 12 to 1024 characters.")

    account = db.get(AuthAccountTable, actor.user_id)
    password_hash = account.password_hash if account else DUMMY_PASSWORD_HASH
    if (
        not verify_password(body.current_password.get_secret_value(), password_hash)
        or account is None
        or not account.is_active
    ):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")

    new_hash = hash_password(new_password)
    db.rollback()
    db.exec(text("BEGIN IMMEDIATE"))
    account = db.get(AuthAccountTable, actor.user_id)
    if account is None or not account.is_active or account.password_hash != password_hash:
        raise unauthorized()

    other_session_ids = list(db.exec(
        select(AuthSessionTable.session_id).where(
            AuthSessionTable.user_id == actor.user_id,
            AuthSessionTable.session_id != actor.session_id,
        )
    ).all())
    account.password_hash = new_hash
    db.add(account)
    db.exec(delete(AuthSessionTable).where(
        AuthSessionTable.user_id == actor.user_id,
        AuthSessionTable.session_id != actor.session_id,
    ))
    db.commit()
    for session_id in other_session_ids:
        background_tasks.add_task(_clear_chat_session, request, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    actor: CurrentUser, request: Request, background_tasks: BackgroundTasks, db: Session = Depends(get_db),
) -> Response:
    db.exec(delete(AuthSessionTable).where(AuthSessionTable.session_id == actor.session_id))
    db.commit()
    background_tasks.add_task(_clear_chat_session, request, actor.session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
