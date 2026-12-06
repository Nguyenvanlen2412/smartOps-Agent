import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlmodel import Session

from mock_api.database import get_db
from mock_api.models import AuthAccountTable, Role, UserTable

load_dotenv()

TOKEN_ISSUER = "smartops"
TOKEN_AUDIENCE = "smartops-api"
TOKEN_ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(minutes=30)
bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    user_id: str
    name: str
    role: Role


def hash_password(password: str) -> str:
    return Argon2id(
        salt=secrets.token_bytes(16), length=32, iterations=2,
        lanes=1, memory_cost=19 * 1024,
    ).derive_phc_encoded(password.encode("utf-8"))


# An unknown account follows the same password verification path.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def verify_password(password: str, password_hash: str) -> bool:
    try:
        Argon2id.verify_phc_encoded(password.encode("utf-8"), password_hash)
    except (InvalidKey, ValueError):
        return False
    return True


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or missing credentials. Sign in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _signing_key() -> str:
    key = os.getenv("JWT_SECRET_KEY", "")
    if len(key.encode("utf-8")) < 32:
        raise HTTPException(status_code=503, detail="Authentication is not configured.")
    return key


def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "iss": TOKEN_ISSUER,
            "aud": TOKEN_AUDIENCE,
            "iat": now,
            "exp": now + TOKEN_LIFETIME,
        },
        _signing_key(),
        algorithm=TOKEN_ALGORITHM,
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> Principal:
    if credentials is None:
        raise unauthorized()

    try:
        claims = jwt.decode(
            credentials.credentials,
            _signing_key(),
            algorithms=[TOKEN_ALGORITHM],
            issuer=TOKEN_ISSUER,
            audience=TOKEN_AUDIENCE,
            options={"require": ["sub", "iat", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized() from None

    account = db.get(AuthAccountTable, claims["sub"])
    user = db.get(UserTable, claims["sub"])
    if account is None or user is None:
        raise unauthorized()
    return Principal(user_id=user.user_id, name=user.name, role=account.role)


CurrentUser = Annotated[Principal, Depends(get_current_user)]


def require_admin(actor: CurrentUser) -> Principal:
    if actor.role != Role.ADMIN:
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return actor


def require_owner(
    actor: Principal, owner_id: str, *, detail: str, allow_admin: bool = False,
) -> None:
    if actor.user_id != owner_id and not (allow_admin and actor.role == Role.ADMIN):
        raise HTTPException(status_code=404, detail=detail)
