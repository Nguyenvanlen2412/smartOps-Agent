from concurrent.futures import ThreadPoolExecutor
import json

import pytest
from sqlmodel import Session, SQLModel, create_engine

from mock_api import database
from mock_api.models import OrderActionTable, OrderItemTable, OrderTable, ProductTable
from tests.conftest import OTHER_ID, OWNER_ID, confirm_order_preview, sign_in


def _preview(client, headers, items):
    return client.post("/order-actions/preview", headers=headers, json={
        "action": "create", "items": items, "payment": "COD", "delivery_address": "Test address",
        "contact_phone": "0901234567",
    })


@pytest.mark.parametrize(("items", "expected_status"), [
    ([], 422),
    ([{"product_id": "PROD-001", "quantity": 0}], 422),
    ([{"product_id": "PROD-001", "quantity": -1}], 422),
    ([{"product_id": "PROD-001", "quantity": True}], 422),
    ([{"product_id": "PROD-001", "quantity": 1, "price_vnd": 1}], 422),
    ([{"product_id": "PROD-UNKNOWN", "quantity": 1}], 404),
])
def test_checkout_rejects_invalid_cart_items(api_client, items, expected_status):
    headers = sign_in(api_client, OWNER_ID)
    assert _preview(api_client, headers, items).status_code == expected_status


@pytest.mark.parametrize("phone", [None, "   ", "1234567", "+84 90 ext 1", 901234567])
def test_checkout_requires_valid_delivery_phone(api_client, phone):
    headers = sign_in(api_client, OWNER_ID)
    body = {"items": [{"product_id": "PROD-001", "quantity": 1}], "payment": "COD"}
    if phone is not None:
        body["contact_phone"] = phone
    for path, request_body in [("/orders", body), ("/order-actions/preview", {"action": "create", **body})]:
        response = api_client.post(path, headers=headers, json=request_body)
        assert response.status_code == 422
        assert any(error["loc"][-1] == "contact_phone" for error in response.json()["detail"])


def test_checkout_combines_duplicate_lines_and_cancel_releases_stock_once(api_client):
    headers = sign_in(api_client, OWNER_ID)
    product = api_client.get("/products/PROD-001").json()
    stock = product["stock_quantity"]
    response = _preview(api_client, headers, [
        {"product_id": " prod-001 ", "quantity": stock}, {"product_id": "PROD-001", "quantity": 1},
    ])
    assert response.status_code == 409

    preview = _preview(api_client, headers, [
        {"product_id": " prod-001 ", "quantity": stock - 1}, {"product_id": "PROD-001", "quantity": 1},
    ]).json()
    assert preview["change"]["items"] == [{
        "product_id": "PROD-001", "name": product["name"], "quantity": stock, "price_vnd": product["price_vnd"],
    }]
    assert preview["change"]["total_vnd"] == stock * product["price_vnd"]
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == stock

    response = confirm_order_preview(api_client, headers, preview)
    assert response.status_code == 200
    order_id = response.json()["order_id"]
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == 0

    cancellation = api_client.post(f"/orders/{order_id}/cancel", headers=headers, json={})
    assert cancellation.status_code == 202
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == 0
    first = confirm_order_preview(api_client, headers, cancellation.json())
    retry = confirm_order_preview(api_client, headers, cancellation.json())
    assert first.status_code == retry.status_code == 200
    assert first.json() == retry.json()
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == stock


def test_price_change_requires_new_preview_and_order_keeps_confirmed_price(api_client, isolated_api_db):
    headers = sign_in(api_client, OWNER_ID)
    order_count = len(api_client.get("/orders/me", headers=headers).json())
    items = [{"product_id": "PROD-001", "quantity": 2}]
    first_preview = _preview(api_client, headers, items).json()
    with Session(isolated_api_db) as db:
        product = db.get(ProductTable, "PROD-001")
        stock = product.stock_quantity
        product.price_vnd += 100_000
        price = product.price_vnd
        db.commit()

    assert confirm_order_preview(api_client, headers, first_preview).status_code == 409
    assert len(api_client.get("/orders/me", headers=headers).json()) == order_count
    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == stock
    new_preview = _preview(api_client, headers, items).json()
    response = confirm_order_preview(api_client, headers, new_preview)
    assert response.status_code == 200
    order_id = response.json()["order_id"]

    with Session(isolated_api_db) as db:
        product = db.get(ProductTable, "PROD-001")
        product.price_vnd += 100_000
        db.commit()

    order = api_client.get(f"/orders/{order_id}", headers=headers).json()
    assert order["items"][0]["price_vnd"] == price
    assert order["total_vnd"] == 2 * price


def test_competing_previews_cannot_oversell_or_partially_deduct_stock(api_client):
    first_headers = sign_in(api_client, OWNER_ID)
    second_headers = sign_in(api_client, OTHER_ID)
    stock = api_client.get("/products/PROD-001").json()["stock_quantity"]
    items = [{"product_id": "PROD-002", "quantity": 1}, {"product_id": "PROD-001", "quantity": stock}]
    other_stock = api_client.get("/products/PROD-002").json()["stock_quantity"]
    first = _preview(api_client, first_headers, items)
    second = _preview(api_client, second_headers, items)
    assert first.status_code == second.status_code == 201

    with ThreadPoolExecutor(max_workers=2) as executor:
        calls = [
            executor.submit(confirm_order_preview, api_client, headers, preview.json())
            for headers, preview in [(first_headers, first), (second_headers, second)]
        ]
        assert sorted(call.result().status_code for call in calls) == [200, 409]

    assert api_client.get("/products/PROD-001").json()["stock_quantity"] == 0
    assert api_client.get("/products/PROD-002").json()["stock_quantity"] == other_stock - 1


def test_legacy_pending_checkout_requires_fresh_quote(api_client, isolated_api_db):
    headers = sign_in(api_client, OWNER_ID)
    preview = _preview(api_client, headers, [{"product_id": "PROD-001", "quantity": 1}]).json()
    with Session(isolated_api_db) as db:
        action = db.get(OrderActionTable, preview["action_id"])
        action.payload_json = json.dumps({
            "action": "create", "items": [{"name": "Old product", "quantity": 1, "price_vnd": 1}], "payment": "COD",
        })
        db.commit()

    assert confirm_order_preview(api_client, headers, preview).status_code == 409


def test_pre_existing_checkout_preview_without_phone_requires_new_preview(api_client, isolated_api_db):
    headers = sign_in(api_client, OWNER_ID)
    preview = _preview(api_client, headers, [{"product_id": "PROD-001", "quantity": 1}]).json()
    with Session(isolated_api_db) as db:
        action = db.get(OrderActionTable, preview["action_id"])
        payload = json.loads(action.payload_json)
        del payload["contact_phone"]
        action.payload_json = json.dumps(payload)
        db.commit()

    response = confirm_order_preview(api_client, headers, preview)
    assert response.status_code == 409
    assert "phone number" in response.json()["detail"]


def test_legacy_orders_load_after_phone_column_upgrade(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'legacy-phones.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    try:
        SQLModel.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE orders DROP COLUMN contact_phone")
            connection.exec_driver_sql(
                "INSERT INTO orders (order_id, customer, user_id, status, payment, order_date) "
                "VALUES ('VN0001', 'Legacy customer', 'U00001', 'Processing', 'COD', '2025-05-21')"
            )

        database.init_db()
        database.init_db()
        with Session(engine) as db:
            order = db.get(OrderTable, "VN0001")
            assert order.status == "Processing"
            assert order.contact_phone is None
    finally:
        engine.dispose()


def test_legacy_order_items_keep_their_historical_values_after_upgrade(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{(tmp_path / 'legacy-orders.db').as_posix()}")
    monkeypatch.setattr(database, "engine", engine)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id VARCHAR NOT NULL, "
                "name VARCHAR NOT NULL, quantity INTEGER NOT NULL, price_vnd INTEGER NOT NULL)"
            )
            connection.exec_driver_sql("INSERT INTO order_items VALUES (1, 'VN0001', 'Old product', 2, 7000)")

        database.init_db()
        database.init_db()

        with Session(engine) as db:
            item = db.get(OrderItemTable, 1)
            assert (item.product_id, item.name, item.quantity, item.price_vnd) == (None, "Old product", 2, 7000)
    finally:
        engine.dispose()
