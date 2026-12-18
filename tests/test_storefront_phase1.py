import pytest
from sqlmodel import Session, SQLModel, create_engine

from mock_api import database
from mock_api.models import OrderTable, ProductTable
from tests.conftest import OTHER_ID, OWNER_ID, TEST_PASSWORD, confirm_order_preview, sign_in


def test_seeded_catalog_has_expanded_products_and_image_urls(api_client):
    response = api_client.get("/products")
    assert response.status_code == 200
    products = response.json()
    assert len(products) >= 28

    first = api_client.get("/products/PROD-001").json()
    assert first["image_url"] == "/media/product-1.webp"

    out_of_stock = api_client.get("/products", params={"in_stock": False}).json()
    assert len(out_of_stock) >= 2

    under_3m = api_client.get("/products", params={"max_price": 3_000_000}).json()
    assert all(item["price_vnd"] <= 3_000_000 for item in under_3m)
    assert any(item["product_id"] == "PROD-028" for item in under_3m)


@pytest.mark.parametrize(("product_id", "shipping_method", "expected_fee"), [
    ("PROD-028", "Standard", 30_000),   # 290,000 VND < 500,000 VND threshold
    ("PROD-002", "Standard", 0),        # 2,190,000 VND >= 500,000 VND -> Free Shipping
    ("PROD-002", "Express", 60_000),
    ("PROD-002", "Same-Day", 90_000),
])
def test_checkout_calculates_shipping_fee_and_records_transaction(
    api_client, product_id, shipping_method, expected_fee,
):
    headers = sign_in(api_client, OWNER_ID)
    product = api_client.get(f"/products/{product_id}").json()
    payment = "Cash on Delivery (COD)" if shipping_method == "Standard" else "VNPay QR"

    preview_resp = api_client.post("/orders", headers=headers, json={
        "items": [{"product_id": product_id, "quantity": 1}],
        "payment": payment,
        "shipping_method": shipping_method,
        "delivery_address": "144 Xuan Thuy, Cau Giay, Hanoi",
        "contact_phone": "0901234567",
    })
    assert preview_resp.status_code == 202
    preview = preview_resp.json()
    assert preview["change"]["subtotal_vnd"] == product["price_vnd"]
    assert preview["change"]["shipping_method"] == shipping_method
    assert preview["change"]["shipping_fee_vnd"] == expected_fee
    assert preview["change"]["total_vnd"] == product["price_vnd"] + expected_fee

    confirmed = confirm_order_preview(api_client, headers, preview)
    assert confirmed.status_code == 200
    order = confirmed.json()
    assert order["shipping_method"] == shipping_method
    assert order["shipping_fee_vnd"] == expected_fee
    assert order["subtotal_vnd"] == product["price_vnd"]
    assert order["total_vnd"] == product["price_vnd"] + expected_fee

    txns_resp = api_client.get("/transactions/me", headers=headers)
    assert txns_resp.status_code == 200
    linked = [t for t in txns_resp.json() if t["linked_order"] == order["order_id"]]
    assert len(linked) == 1
    assert linked[0]["amount_vnd"] == order["total_vnd"]
    assert linked[0]["payment_method"] == payment
    assert linked[0]["status"] == ("Pending" if "COD" in payment else "Completed")


def test_update_my_profile_and_reject_duplicate_email(api_client):
    headers = sign_in(api_client, OWNER_ID)
    other_headers = sign_in(api_client, OTHER_ID)
    other_email = api_client.get("/users/me", headers=other_headers).json()["email"]

    assert api_client.patch("/users/me", headers=headers, json={}).status_code == 422
    assert api_client.patch("/users/me", headers=headers, json={"email": other_email}).status_code == 409

    updated = api_client.patch("/users/me", headers=headers, json={
        "name": "Nguyen Van An Updated",
        "email": "an.updated@example.com",
    })
    assert updated.status_code == 200
    assert updated.json()["name"] == "Nguyen Van An Updated"
    assert updated.json()["email"] == "an.updated@example.com"

    # Login now works with the updated email
    login = api_client.post("/auth/login", json={"email": "an.updated@example.com", "password": TEST_PASSWORD})
    assert login.status_code == 200


def test_change_password_keeps_current_session_and_revokes_others(api_client):
    current_session = sign_in(api_client, OWNER_ID)
    other_session = sign_in(api_client, OWNER_ID)
    another_user = sign_in(api_client, OTHER_ID)

    # Wrong current password -> 401
    bad_pw = api_client.post("/auth/change-password", headers=current_session, json={
        "current_password": "wrong-password-123",
        "new_password": "brand-new-secure-password",
    })
    assert bad_pw.status_code == 401

    # Too short new password -> 422
    short_pw = api_client.post("/auth/change-password", headers=current_session, json={
        "current_password": TEST_PASSWORD,
        "new_password": "short",
    })
    assert short_pw.status_code == 422

    # Valid change -> 204, keeps current session, revokes other sessions of same user
    ok = api_client.post("/auth/change-password", headers=current_session, json={
        "current_password": TEST_PASSWORD,
        "new_password": "brand-new-secure-password",
    })
    assert ok.status_code == 204
    assert api_client.get("/users/me", headers=current_session).status_code == 200
    assert api_client.get("/users/me", headers=other_session).status_code == 401
    assert api_client.get("/users/me", headers=another_user).status_code == 200

    # Old password fails, new password succeeds
    assert api_client.post("/auth/login", json={"user_id": OWNER_ID, "password": TEST_PASSWORD}).status_code == 401
    assert api_client.post("/auth/login", json={"user_id": OWNER_ID, "password": "brand-new-secure-password"}).status_code == 200


def test_legacy_db_upgrades_add_shipping_and_image_columns(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'legacy-phase1.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    try:
        SQLModel.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE orders DROP COLUMN shipping_method")
            connection.exec_driver_sql("ALTER TABLE orders DROP COLUMN shipping_fee_vnd")
            connection.exec_driver_sql("ALTER TABLE products DROP COLUMN image_url")
            connection.exec_driver_sql(
                "INSERT INTO products (product_id, name, category, price_vnd, stock_quantity, description, warranty_months) "
                "VALUES ('LEGACY-1', 'Legacy Item', 'Laptops', 10000000, 3, 'Old row', 12)"
            )
            connection.exec_driver_sql(
                "INSERT INTO orders (order_id, customer, user_id, status, payment, order_date) "
                "VALUES ('VN9999', 'Legacy', 'U00001', 'Processing', 'COD', '2025-05-21')"
            )

        database.init_db()
        database.init_db()
        with Session(engine) as db:
            prod = db.get(ProductTable, "LEGACY-1")
            order = db.get(OrderTable, "VN9999")
            assert prod.image_url is None
            assert order.shipping_method == "Standard"
            assert order.shipping_fee_vnd == 0
    finally:
        engine.dispose()
