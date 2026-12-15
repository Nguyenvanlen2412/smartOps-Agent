from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlmodel import Session, select

from mock_api.auth import verify_password
from mock_api.models import AuthAccountTable, Role, UserTable
from tests.conftest import ADMIN_ID, OTHER_ID, OWNER_ID, TEST_PASSWORD, sign_in


SIGNUP = {"name": " New Customer ", "email": "New.Customer@EXAMPLE.COM", "password": TEST_PASSWORD}


def test_signup_creates_customer_who_can_sign_in(api_client, isolated_api_db):
    signup = api_client.post("/auth/signup", json=SIGNUP)
    assert signup.status_code == 201
    user_id = signup.json()["user_id"]
    assert user_id.startswith("U") and user_id[1:].isdigit()
    assert signup.json() == {"user_id": user_id, "role": "user"}

    with Session(isolated_api_db) as db:
        account = db.get(AuthAccountTable, user_id)
        assert account.role == Role.USER
        assert account.password_hash.startswith("$argon2id$")
        assert verify_password(TEST_PASSWORD, account.password_hash)

    login = api_client.post("/auth/login", json={"email": "  New.Customer@EXAMPLE.COM  ", "password": TEST_PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    profile = api_client.get("/users/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json() == {"user_id": user_id, "name": "New Customer", "email": "new.customer@example.com"}
    assert api_client.get("/orders/VN1024", headers=headers).status_code == 404
    assert api_client.patch("/tickets/TKT-0882", json={"status": "Resolved"}, headers=headers).status_code == 403


def test_existing_admin_can_sign_in_by_email(api_client):
    response = api_client.post("/auth/login", json={"email": "ADMIN@EXAMPLE.TEST", "password": TEST_PASSWORD})
    assert response.status_code == 200
    assert response.json()["user_id"] == ADMIN_ID
    assert response.json()["role"] == "admin"


def test_email_sign_in_rejects_ambiguous_existing_accounts(api_client, isolated_api_db):
    with Session(isolated_api_db) as db:
        db.get(UserTable, OTHER_ID).email = " VAN.AN@GMAIL.COM "
        db.commit()

    response = api_client.post("/auth/login", json={"email": "van.an@gmail.com", "password": TEST_PASSWORD})
    assert response.status_code == 401
    assert api_client.get("/users/me", headers=sign_in(api_client, OWNER_ID)).status_code == 200


def test_login_with_two_identifiers_is_rejected_without_echoing_credentials(api_client):
    response = api_client.post("/auth/login", json={"email": "van.an@gmail.com", "user_id": OWNER_ID, "password": TEST_PASSWORD})
    assert response.status_code == 422
    assert TEST_PASSWORD not in response.text


def test_signup_rejects_email_on_existing_unprovisioned_profile(api_client, isolated_api_db):
    with Session(isolated_api_db) as db:
        db.add(UserTable(user_id="U99999", name="Existing Customer", email="  Exísting@Example.com  "))
        db.commit()

    response = api_client.post("/auth/signup", json={**SIGNUP, "email": "exísting@example.com"})
    assert response.status_code == 409
    with Session(isolated_api_db) as db:
        assert db.get(AuthAccountTable, "U99999") is None


@pytest.mark.parametrize("overrides", [
    {"email": "invalid-email"},
    {"password": "too-short"},
    {"name": "  "},
    {"role": "admin"},
    {"user_id": OWNER_ID},
])
def test_signup_rejects_invalid_inputs(api_client, overrides):
    response = api_client.post("/auth/signup", json={**SIGNUP, **overrides})
    assert response.status_code == 422
    assert (overrides.get("password") or TEST_PASSWORD) not in response.text


@pytest.mark.parametrize("path", ["/auth/signup", "/auth/login"])
def test_auth_validation_does_not_echo_password(api_client, path):
    response = api_client.post(path, json={"password": TEST_PASSWORD})
    assert response.status_code == 422
    assert TEST_PASSWORD not in response.text


def test_concurrent_signup_creates_one_account_per_email(api_client, isolated_api_db):
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(api_client.post, "/auth/signup", json=SIGNUP)
        second = executor.submit(
            api_client.post, "/auth/signup", json={**SIGNUP, "email": "new.customer@example.com"},
        )
        assert sorted([first.result().status_code, second.result().status_code]) == [201, 409]

    with Session(isolated_api_db) as db:
        user_id = db.exec(select(UserTable.user_id).where(UserTable.email == "new.customer@example.com")).one()
        assert db.get(AuthAccountTable, user_id) is not None
