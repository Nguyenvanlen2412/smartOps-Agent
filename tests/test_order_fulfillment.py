from email.headerregistry import Address
from unittest.mock import patch

from sqlmodel import Session, select

from mock_api.models import OrderReceiptTable, UserTable
from mock_api.order_receipts import OrderEmailSettings, send_next_order_receipt
from tests.conftest import ADMIN_ID, OWNER_ID, confirm_order_preview, sign_in


def test_new_order_enters_staff_queue_and_requires_admin_approval(api_client, isolated_api_db):
    customer = sign_in(api_client, OWNER_ID)
    admin = sign_in(api_client, ADMIN_ID)
    pending = "/orders/admin/pending"
    preview = api_client.post("/order-actions/preview", headers=customer, json={
        "action": "create", "items": [{"product_id": "PROD-001", "quantity": 1}],
        "payment": "COD", "delivery_address": "Test delivery address", "contact_phone": "0901234567",
    }).json()
    assert api_client.get(pending, headers=customer).status_code == 403
    assert api_client.get(pending, headers=admin).json() == []

    order = confirm_order_preview(api_client, customer, preview).json()
    order_id = order["order_id"]
    assert order["status"] == "Awaiting Confirmation"
    assert order["delivery_address"] == "Test delivery address"
    assert order["tracking_number"] is None
    entry, = api_client.get(pending, headers=admin).json()
    assert entry["order_id"] == order_id
    assert entry["contact_phone"] == "0901234567"
    assert order_id in api_client.get("/users/me/summary", headers=customer).json()["active_orders"]

    approve = f"/orders/admin/{order_id}/approve"
    assert api_client.post(approve, headers=customer).status_code == 403
    approved = api_client.post(approve, headers=admin)
    assert approved.status_code == 200
    assert approved.json()["status"] == "Processing"
    assert approved.json()["tracking_number"] is None
    assert api_client.post(approve, headers=admin).json() == approved.json()
    assert api_client.get(pending, headers=admin).json() == []
    assert api_client.get(f"/orders/{order_id}", headers=customer).json()["status"] == "Processing"
    with Session(isolated_api_db) as db:
        assert db.exec(select(OrderReceiptTable)).first() is None


def test_receipt_only_queued_once_and_retried_without_recreating_order(api_client, isolated_api_db):
    settings = OrderEmailSettings("smtp.example.test", 587, Address(addr_spec="orders@example.test"))
    api_client.app.state.order_email_settings = settings
    headers = sign_in(api_client, OWNER_ID)
    preview = api_client.post("/orders", headers=headers, json={
        "items": [{"product_id": "PROD-002", "quantity": 2}], "payment": "COD", "contact_phone": "0901234567",
    }).json()
    with Session(isolated_api_db) as db:
        assert db.exec(select(OrderReceiptTable)).first() is None

    response = confirm_order_preview(api_client, headers, preview)
    assert response.status_code == 200
    order_id = response.json()["order_id"]
    assert confirm_order_preview(api_client, headers, preview).json()["order_id"] == order_id

    with patch("mock_api.order_receipts._send_email", side_effect=[ConnectionError, None]) as send:
        assert send_next_order_receipt(isolated_api_db, settings) is True
        assert send_next_order_receipt(isolated_api_db, settings) is False
        with Session(isolated_api_db) as db:
            receipt, = db.exec(select(OrderReceiptTable)).all()
            assert receipt.order_id == order_id
            assert receipt.sent_at is None
            receipt.next_attempt_at = 0
            customer_email = db.get(UserTable, OWNER_ID).email
            db.commit()

        assert send_next_order_receipt(isolated_api_db, settings) is True
        assert send_next_order_receipt(isolated_api_db, settings) is False
        first, last = [call.args[1] for call in send.call_args_list]
        assert last["Message-ID"] == first["Message-ID"]
        assert str(last["To"]) == customer_email
        assert order_id in str(last["Subject"])
        assert "4.380.000 ₫" in last.get_content()

    with Session(isolated_api_db) as db:
        assert db.get(OrderReceiptTable, order_id).sent_at is not None
