import sys
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine, select

from mock_api import auth, database, main, provision_account
from mock_api.models import AuthAccountTable, AuthSessionTable
from mock_api.routers import auth_router
from tests.conftest import OTHER_ID, OWNER_ID, TEST_PASSWORD, sign_in


NEW_PASSWORD = "new-smartops-test-password"


def _login(client, password=TEST_PASSWORD):
    return client.post("/auth/login", json={"user_id": OWNER_ID, "password": password})


def _manage(monkeypatch, engine, operation):
    with monkeypatch.context() as settings:
        settings.setattr(provision_account, "engine", engine)
        settings.setattr(provision_account, "getpass", lambda prompt: NEW_PASSWORD)
        settings.setattr(sys, "argv", ["provision_account", OWNER_ID, operation])
        provision_account.main()


def test_logout_revokes_only_the_calling_session(api_client):
    first_session = sign_in(api_client, OWNER_ID)
    second_session = sign_in(api_client, OWNER_ID)
    assert first_session != second_session

    assert api_client.post("/auth/logout").status_code == 401
    response = api_client.post("/auth/logout", headers=first_session)
    assert response.status_code == 204
    assert response.content == b""
    assert api_client.get("/users/me", headers=first_session).status_code == 401
    assert api_client.post("/auth/logout", headers=first_session).status_code == 401
    assert api_client.get("/users/me", headers=second_session).status_code == 200


def test_disable_revokes_all_sessions_and_enable_requires_fresh_login(api_client, isolated_api_db, monkeypatch):
    old_sessions = [sign_in(api_client, OWNER_ID), sign_in(api_client, OWNER_ID)]
    other_session = sign_in(api_client, OTHER_ID)

    _manage(monkeypatch, isolated_api_db, "--disable")
    assert _login(api_client).status_code == 401
    for headers in old_sessions:
        assert api_client.get("/users/me", headers=headers).status_code == 401
    assert api_client.get("/users/me", headers=other_session).status_code == 200

    _manage(monkeypatch, isolated_api_db, "--enable")
    for headers in old_sessions:
        assert api_client.get("/users/me", headers=headers).status_code == 401
    assert api_client.get("/users/me", headers=sign_in(api_client, OWNER_ID)).status_code == 200


def test_password_reset_revokes_all_sessions_and_replaces_password(api_client, isolated_api_db, monkeypatch):
    old_sessions = [sign_in(api_client, OWNER_ID), sign_in(api_client, OWNER_ID)]
    other_session = sign_in(api_client, OTHER_ID)

    _manage(monkeypatch, isolated_api_db, "--reset-password")
    assert _login(api_client).status_code == 401
    for headers in old_sessions:
        assert api_client.get("/users/me", headers=headers).status_code == 401
    assert api_client.get("/users/me", headers=other_session).status_code == 200

    response = _login(api_client, NEW_PASSWORD)
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert api_client.get("/users/me", headers=headers).status_code == 200


@pytest.mark.parametrize("operation", ["--disable", "--reset-password"])
@pytest.mark.parametrize("identifier", [{"user_id": OWNER_ID}, {"email": "van.an@gmail.com"}])
def test_in_progress_login_cannot_issue_session_after_account_change(
    api_client, isolated_api_db, monkeypatch, operation, identifier,
):
    def verify_then_change_account(password, password_hash):
        valid = auth.verify_password(password, password_hash)
        _manage(monkeypatch, isolated_api_db, operation)
        return valid

    monkeypatch.setattr(auth_router, "verify_password", verify_then_change_account)
    assert api_client.post("/auth/login", json={**identifier, "password": TEST_PASSWORD}).status_code == 401
    with Session(isolated_api_db) as db:
        assert db.exec(select(AuthSessionTable)).first() is None


def test_provision_rejects_an_email_already_used_for_login(isolated_api_db, monkeypatch):
    monkeypatch.setattr(provision_account, "engine", isolated_api_db)
    monkeypatch.setattr(provision_account, "getpass", lambda prompt: NEW_PASSWORD)
    monkeypatch.setattr(sys, "argv", [
        "provision_account", "ADMIN002", "--role", "admin", "--name", "Second Admin", "--email", "ADMIN@EXAMPLE.TEST",
    ])

    with pytest.raises(SystemExit) as failure:
        provision_account.main()
    assert failure.value.code == 2
    with Session(isolated_api_db) as db:
        assert db.get(AuthAccountTable, "ADMIN002") is None


def test_legacy_database_upgrades_and_requires_new_session(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(main, "engine", engine)
    signing_key = "test-only-legacy-signing-key-32-bytes"
    monkeypatch.setenv("JWT_SECRET_KEY", signing_key)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE users (user_id TEXT PRIMARY KEY, name TEXT, email TEXT)")
            connection.exec_driver_sql(
                "CREATE TABLE auth_accounts (user_id TEXT PRIMARY KEY REFERENCES users (user_id), "
                "password_hash TEXT NOT NULL, role VARCHAR(5) NOT NULL)"
            )
            connection.exec_driver_sql(
                "INSERT INTO users VALUES (?, ?, ?)", (OWNER_ID, "Existing Customer", "existing@example.com"),
            )
            connection.exec_driver_sql(
                "INSERT INTO auth_accounts VALUES (?, ?, ?)", (OWNER_ID, auth.hash_password(TEST_PASSWORD), "USER"),
            )

        now = datetime.now(timezone.utc)
        old_token = jwt.encode(
            {
                "sub": OWNER_ID, "iss": auth.TOKEN_ISSUER, "aud": auth.TOKEN_AUDIENCE,
                "iat": now, "exp": now + timedelta(minutes=30),
            },
            signing_key, algorithm=auth.TOKEN_ALGORITHM,
        )
        with TestClient(main.app) as client:
            database.init_db()
            assert client.get("/users/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
            profile = client.get("/users/me", headers=sign_in(client, OWNER_ID))
            assert profile.status_code == 200
            assert profile.json()["name"] == "Existing Customer"

        with Session(engine) as db:
            assert db.get(AuthAccountTable, OWNER_ID).is_active is True
    finally:
        engine.dispose()
