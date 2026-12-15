from concurrent.futures import ThreadPoolExecutor
import time

from sqlmodel import Session

from mock_api.models import OrderActionTable
from tests.conftest import OTHER_ID, OWNER_ID, confirm_order_preview, sign_in


def _address_preview(client, headers, new_address="42 Test Street, Hanoi"):
    response = client.post("/order-actions/preview", headers=headers, json={
        "action": "update_address", "order_id": "VN1024", "new_address": new_address,
    })
    assert response.status_code == 201
    return response.json()


def test_confirmation_requires_original_session_and_token(api_client):
    headers = sign_in(api_client, OWNER_ID)
    original = api_client.get("/orders/VN1024", headers=headers).json()
    preview = _address_preview(api_client, headers)
    path = f"/order-actions/{preview['action_id']}/confirm"
    assert confirm_order_preview(api_client, {}, preview).status_code == 401

    for user_id in (OWNER_ID, OTHER_ID):
        assert confirm_order_preview(api_client, sign_in(api_client, user_id), preview).status_code == 404
    assert api_client.post(path, headers=headers, json={"confirmation_token": "invalid"}).status_code == 403
    response = api_client.post(path, headers=headers, json={
        "confirmation_token": preview["confirmation_token"], "new_address": "Different address",
    })
    assert response.status_code == 422
    assert api_client.get("/orders/VN1024", headers=headers).json() == original

    assert confirm_order_preview(api_client, headers, preview).json()["delivery_address"] == "42 Test Street, Hanoi"


def test_expired_confirmation_preserves_order(api_client, isolated_api_db):
    headers = sign_in(api_client, OWNER_ID)
    original = api_client.get("/orders/VN1024", headers=headers).json()
    preview = _address_preview(api_client, headers)
    with Session(isolated_api_db) as db:
        record = db.get(OrderActionTable, preview["action_id"])
        record.expires_at = int(time.time()) - 1
        db.commit()

    assert confirm_order_preview(api_client, headers, preview).status_code == 410
    assert api_client.get("/orders/VN1024", headers=headers).json() == original


def test_stale_confirmation_does_not_overwrite_new_address(api_client):
    headers = sign_in(api_client, OWNER_ID)
    first = _address_preview(api_client, headers, "First address")
    second = _address_preview(api_client, headers, "Second address")

    assert confirm_order_preview(api_client, headers, second).status_code == 200
    assert confirm_order_preview(api_client, headers, first).status_code == 409
    assert api_client.get("/orders/VN1024", headers=headers).json()["delivery_address"] == "Second address"


def test_concurrent_checkout_confirmation_creates_one_order(api_client):
    headers = sign_in(api_client, OWNER_ID)
    order_count = len(api_client.get("/orders/me", headers=headers).json())
    in_stock = api_client.get("/products/PROD-001").json()["stock_quantity"]
    response = api_client.post("/order-actions/preview", headers=headers, json={
        "action": "create", "items": [{"product_id": "PROD-001", "quantity": 2}],
        "payment": "COD", "delivery_address": "Test address", "contact_phone": "0901234567",
    })
    assert response.status_code == 201
    preview = response.json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [executor.submit(confirm_order_preview, api_client, headers, preview) for _ in range(2)]
        first, second = (call.result() for call in calls)

    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert len(api_client.get("/orders/me", headers=headers).json()) == order_count + 1
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == in_stock - 2
