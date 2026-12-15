from datetime import timedelta

import pytest
from sqlmodel import Session

from mock_api import auth
from mock_api.models import AuthAccountTable, Role
from tests.conftest import ADMIN_ID, OTHER_ID, OWNER_ID, TEST_PASSWORD, confirm_order_preview, sign_in


@pytest.mark.parametrize(
    ("user_id", "expected_status"),
    [(OWNER_ID, 200), (OTHER_ID, 404), (None, 401), (ADMIN_ID, 200)],
)
def test_order_access(api_client, user_id, expected_status):
    headers = sign_in(api_client, user_id) if user_id else {}
    response = api_client.get("/orders/VN1024", headers=headers)

    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json()["user_id"] == OWNER_ID
    elif expected_status == 404:
        assert response.json() == {"detail": "Order ID 'VN1024' not found in our system."}
    else:
        assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("path", [
    f"/orders/user/{OWNER_ID}",
    f"/tickets/user/{OWNER_ID}",
    "/tickets/TKT-0882",
    f"/users/{OWNER_ID}",
    f"/users/{OWNER_ID}/summary",
    "/transactions/TXN-20250518-00421",
])
def test_customer_records_require_owner_or_admin(api_client, path):
    assert api_client.get(path).status_code == 401
    assert api_client.get(path, headers=sign_in(api_client, OWNER_ID)).status_code == 200
    assert api_client.get(path, headers=sign_in(api_client, OTHER_ID)).status_code == 404
    assert api_client.get(path, headers=sign_in(api_client, ADMIN_ID)).status_code == 200


@pytest.mark.parametrize("path", ["/orders/me", "/tickets/me", "/users/me", "/users/me/summary"])
def test_me_routes_resolve_authenticated_identity(api_client, path):
    assert api_client.get(path).status_code == 401
    response = api_client.get(path, headers=sign_in(api_client, OWNER_ID))
    assert response.status_code == 200
    records = response.json()
    if isinstance(records, dict):
        records = [records]
    assert records
    assert all(record["user_id"] == OWNER_ID for record in records)


@pytest.mark.parametrize(("method", "action", "payload"), [
    ("POST", "cancel", {"reason": "No longer needed"}),
    ("PATCH", "address", {"new_address": "Different address"}),
    ("POST", "return", {"reason": "Damaged"}),
])
def test_customer_order_changes_require_ownership(api_client, method, action, payload):
    path = f"/orders/VN1024/{action}"
    assert api_client.request(method, path, json=payload).status_code == 401
    for user_id in (OTHER_ID, ADMIN_ID):
        assert api_client.request(
            method, path, json=payload, headers=sign_in(api_client, user_id),
        ).status_code == 404


@pytest.mark.parametrize(("path", "payload"), [
    ("/orders", {"items": [{"product_id": "PROD-001", "quantity": 1}], "payment": "COD", "contact_phone": "0901234567"}),
    ("/tickets", {"issue": "Test issue"}),
])
def test_creation_uses_authenticated_owner(api_client, path, payload):
    assert api_client.post(path, json=payload).status_code == 401
    headers = sign_in(api_client, OWNER_ID)
    assert api_client.post(path, headers=headers, json={**payload, "user_id": OTHER_ID}).status_code == 404
    response = api_client.post(path, headers=headers, json=payload)
    if path == "/orders":
        assert response.status_code == 202
        response = confirm_order_preview(api_client, headers, response.json())
    assert response.status_code == 200
    assert response.json()["user_id"] == OWNER_ID


def test_ticket_update_requires_admin_even_for_owner(api_client):
    path = "/tickets/TKT-0882"
    payload = {"status": "Resolved"}
    owner_headers = sign_in(api_client, OWNER_ID)
    original_status = api_client.get(path, headers=owner_headers).json()["status"]
    assert api_client.patch(path, json=payload).status_code == 401
    assert api_client.patch(path, headers=owner_headers, json=payload).status_code == 403
    assert api_client.get(path, headers=owner_headers).json()["status"] == original_status
    response = api_client.patch(path, headers=sign_in(api_client, ADMIN_ID), json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "Resolved"


def test_email_notification_requires_admin(api_client):
    payload = {"user_id": OWNER_ID, "subject": "Support update", "message": "Test message"}
    assert api_client.post("/emails/notify", json=payload).status_code == 401
    assert api_client.post("/emails/notify", headers=sign_in(api_client, OWNER_ID), json=payload).status_code == 403
    assert api_client.post("/emails/notify", headers=sign_in(api_client, ADMIN_ID), json=payload).status_code == 200


def test_login_errors_and_expired_token(api_client, monkeypatch):
    for user_id, password in [(OWNER_ID, "wrong-password"), ("UNKNOWN", TEST_PASSWORD)]:
        response = api_client.post("/auth/login", json={"user_id": user_id, "password": password})
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
    monkeypatch.setattr(auth, "TOKEN_LIFETIME", timedelta(seconds=-1))
    headers = sign_in(api_client, OWNER_ID)
    assert api_client.get("/orders/VN1024", headers=headers).status_code == 401


def test_admin_permissions_follow_current_database_role(api_client, isolated_api_db):
    headers = sign_in(api_client, ADMIN_ID)
    with Session(isolated_api_db) as db:
        account = db.get(AuthAccountTable, ADMIN_ID)
        account.role = Role.USER
        db.add(account)
        db.commit()
    assert api_client.patch("/tickets/TKT-0882", headers=headers, json={"status": "Resolved"}).status_code == 403
