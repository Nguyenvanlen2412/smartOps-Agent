import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

from mock_api import database, main
from mock_api.auth import hash_password
from mock_api.models import AuthAccountTable, Role, UserTable
from mock_api.seed import seed_initial_data


TEST_PASSWORD = "smartops-test-password"
OWNER_ID = "U00421"
OTHER_ID = "U00654"
ADMIN_ID = "ADMIN001"


@pytest.fixture
def isolated_api_db(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'smartops.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-smartops-signing-key-32-bytes")
    monkeypatch.setenv("SMTP_HOST", "")

    database.init_db()
    with Session(engine) as db:
        seed_initial_data(db)
        db.add(UserTable(user_id=ADMIN_ID, name="Test Admin", email="admin@example.test"))
        db.flush()
        for user_id in (OWNER_ID, OTHER_ID, "U01245", "U00876", ADMIN_ID):
            role = Role.ADMIN if user_id == ADMIN_ID else Role.USER
            db.add(AuthAccountTable(user_id=user_id, role=role, password_hash=hash_password(TEST_PASSWORD)))
        db.commit()

    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def api_client(isolated_api_db):
    with TestClient(main.app) as client:
        yield client


def sign_in(client, user_id):
    response = client.post("/auth/login", json={"user_id": user_id, "password": TEST_PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def confirm_order_preview(client, headers, preview):
    return client.post(
        f"/order-actions/{preview['action_id']}/confirm",
        headers=headers,
        json={"confirmation_token": preview["confirmation_token"]},
    )
