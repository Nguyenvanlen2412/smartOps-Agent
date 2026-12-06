"""Business behavior of the e-commerce endpoints with authenticated callers."""

from tests.conftest import ADMIN_ID, OWNER_ID, sign_in


def test_create_order(api_client):
    payload = {
        "items": [{"name": "Logitech MX Master 3S", "quantity": 1, "price_vnd": 2190000}],
        "payment": "VNPay QR",
        "delivery_address": "123 Test Street, Hanoi",
        "note": "Deliver during working hours",
    }
    response = api_client.post("/orders", headers=sign_in(api_client, OWNER_ID), json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["order_id"].startswith("VN")
    assert data["status"] == "Processing"
    assert len(data["items"]) == 1


def test_list_user_orders(api_client):
    response = api_client.get(f"/orders/user/{OWNER_ID}", headers=sign_in(api_client, OWNER_ID))
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_cancel_order(api_client):
    response = api_client.post(
        "/orders/VN1029/cancel", headers=sign_in(api_client, "U01245"), json={"reason": "Changed my mind"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "Cancelled"
    assert data["cancellation_reason"] == "Changed my mind"


def test_update_delivery_address(api_client):
    response = api_client.patch(
        "/orders/VN1024/address",
        headers=sign_in(api_client, OWNER_ID),
        json={"new_address": "99 New Address St, Hanoi"},
    )
    assert response.status_code == 200
    assert response.json()["delivery_address"] == "99 New Address St, Hanoi"


def test_request_order_return(api_client):
    response = api_client.post(
        "/orders/VN1025/return",
        headers=sign_in(api_client, "U00876"),
        json={"reason": "Defective item", "refund_method": "VNPay"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "Return Requested"
    assert data["return_reason"] == "Defective item"


def test_search_and_get_products(api_client):
    response = api_client.get("/products?query=MacBook")
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 1
    assert "MacBook" in products[0]["name"]

    response = api_client.get("/products/PROD-001")
    assert response.status_code == 200
    assert response.json()["name"] == "Samsung Galaxy A55 5G"


def test_user_profile_and_summary(api_client):
    headers = sign_in(api_client, OWNER_ID)
    response = api_client.get(f"/users/{OWNER_ID}", headers=headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Nguyen Van An"

    response = api_client.get(f"/users/{OWNER_ID}/summary", headers=headers)
    assert response.status_code == 200
    summary = response.json()
    assert summary["user_id"] == OWNER_ID
    assert "active_orders_count" in summary


def test_user_tickets_and_patch(api_client):
    response = api_client.get(f"/tickets/user/{OWNER_ID}", headers=sign_in(api_client, OWNER_ID))
    assert response.status_code == 200
    assert len(response.json()) >= 1

    response = api_client.patch(
        "/tickets/TKT-0885",
        headers=sign_in(api_client, ADMIN_ID),
        json={"status": "In Progress", "assigned_to": "Agent Specialist"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "In Progress"
    assert data["assigned_to"] == "Agent Specialist"
