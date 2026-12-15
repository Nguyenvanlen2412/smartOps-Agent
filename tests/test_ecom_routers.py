"""Business behavior of the e-commerce endpoints with authenticated callers."""

from tests.conftest import ADMIN_ID, OWNER_ID, confirm_order_preview, sign_in


def test_create_order(api_client):
    payload = {
        "items": [{"product_id": "PROD-002", "quantity": 1}],
        "payment": "VNPay QR",
        "delivery_address": "123 Test Street, Hanoi",
        "contact_phone": "+84 (90) 123-4567",
        "note": "Deliver during working hours",
    }
    headers = sign_in(api_client, OWNER_ID)
    original = api_client.get("/orders/me", headers=headers).json()
    in_stock = api_client.get("/products/PROD-002").json()["stock_quantity"]
    preview = api_client.post("/orders", headers=headers, json=payload)
    assert preview.status_code == 202
    assert preview.json()["change"]["total_vnd"] == 2190000
    assert preview.json()["change"]["contact_phone"] == "+84901234567"
    assert api_client.get("/orders/me", headers=headers).json() == original
    assert api_client.get("/products/PROD-002").json()["stock_quantity"] == in_stock

    response = confirm_order_preview(api_client, headers, preview.json())
    assert response.status_code == 200
    data = response.json()
    assert data["order_id"].startswith("VN")
    assert data["status"] == "Awaiting Confirmation"
    assert data["tracking_number"] is None
    assert data["carrier"] is None
    assert data["estimated_delivery"] is None
    assert data["contact_phone"] == "+84901234567"
    assert data["items"] == [{
        "product_id": "PROD-002", "name": "Logitech MX Master 3S", "quantity": 1, "price_vnd": 2190000,
    }]
    assert data["total_vnd"] == 2190000
    assert api_client.get("/products/PROD-002").json()["stock_quantity"] == in_stock - 1


def test_list_user_orders(api_client):
    response = api_client.get(f"/orders/user/{OWNER_ID}", headers=sign_in(api_client, OWNER_ID))
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1


def test_cancel_order(api_client):
    headers = sign_in(api_client, "U01245")
    in_stock = api_client.get("/products/PROD-006").json()["stock_quantity"]
    preview = api_client.post(
        "/orders/VN1029/cancel", headers=headers, json={"reason": "Changed my mind"},
    )
    assert preview.status_code == 202
    assert api_client.get("/orders/VN1029", headers=headers).json()["status"] == "Processing"
    response = confirm_order_preview(api_client, headers, preview.json())
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "Cancelled"
    assert data["cancellation_reason"] == "Changed my mind"
    assert api_client.get("/products/PROD-006").json()["stock_quantity"] == in_stock


def test_update_delivery_address(api_client):
    headers = sign_in(api_client, OWNER_ID)
    original = api_client.get("/orders/VN1024", headers=headers).json()
    preview = api_client.patch(
        "/orders/VN1024/address",
        headers=headers,
        json={"new_address": "99 New Address St, Hanoi"},
    )
    assert preview.status_code == 202
    assert api_client.get("/orders/VN1024", headers=headers).json() == original
    response = confirm_order_preview(api_client, headers, preview.json())
    assert response.status_code == 200
    assert response.json()["delivery_address"] == "99 New Address St, Hanoi"


def test_request_order_return(api_client):
    headers = sign_in(api_client, "U00876")
    preview = api_client.post(
        "/orders/VN1025/return",
        headers=headers,
        json={"reason": "Defective item", "refund_method": "VNPay"},
    )
    assert preview.status_code == 202
    assert api_client.get("/orders/VN1025", headers=headers).json()["status"] == "Delivered"
    response = confirm_order_preview(api_client, headers, preview.json())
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
