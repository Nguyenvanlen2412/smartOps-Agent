from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlmodel import Session

from mock_api.auth import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    unauthorized,
    verify_password,
)
from mock_api.database import get_db
from mock_api.models import AuthAccountTable, Role, UserTable

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=1024)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: Role


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user_id = body.user_id.strip().upper()
    account = db.get(AuthAccountTable, user_id)
    password_hash = account.password_hash if account else DUMMY_PASSWORD_HASH
    if not verify_password(body.password, password_hash) or account is None:
        raise unauthorized()
    if db.get(UserTable, user_id) is None:
        raise unauthorized()

    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        access_token=create_access_token(user_id), user_id=user_id, role=account.role,
    )
