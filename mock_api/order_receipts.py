import logging
import os
import smtplib
import ssl
import time
from dataclasses import dataclass, field
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate

from anyio import sleep, to_thread
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import Session, select

from mock_api.models import OrderReceiptTable, OrderTable, UserTable


logger = logging.getLogger(__name__)
RETRY_DELAY_SECONDS = 300


@dataclass(frozen=True)
class OrderEmailSettings:
    host: str
    port: int
    sender: Address
    username: str = ""
    password: str = field(default="", repr=False)


def load_order_email_settings() -> OrderEmailSettings | None:
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        return None

    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        sender = Address(display_name="TechShop", addr_spec=os.getenv("SMTP_FROM", "").strip())
        if not 1 <= port <= 65535 or not sender.username or not sender.domain:
            raise ValueError
        username, password = os.getenv("SMTP_USERNAME", ""), os.getenv("SMTP_PASSWORD", "")
        if bool(username) != bool(password):
            raise ValueError
    except ValueError:
        logger.warning("Order receipt email disabled because its SMTP settings are incomplete or invalid.")
        return None

    return OrderEmailSettings(host, port, sender, username, password)


def _receipt_message(settings: OrderEmailSettings, order: OrderTable, customer: UserTable) -> EmailMessage:
    def vnd(value: int) -> str:
        return f"{value:,}".replace(",", ".") + " ₫"

    message = EmailMessage()
    message["From"] = settings.sender
    message["To"] = customer.email
    message["Subject"] = f"TechShop đã nhận đơn hàng {order.order_id}"
    message["Message-ID"] = f"<techshop-order-{order.order_id}@{settings.sender.domain}>"
    message["Date"] = formatdate(usegmt=True)
    lines = [
        f"{item.name} × {item.quantity} — {vnd(item.price_vnd * item.quantity)}" for item in order.items
    ]
    subtotal = sum(item.price_vnd * item.quantity for item in order.items)
    shipping_fee = order.shipping_fee_vnd or 0
    if shipping_fee > 0:
        lines.append(f"Phí vận chuyển ({order.shipping_method}): {vnd(shipping_fee)}")
    total = subtotal + shipping_fee
    message.set_content("\n".join([
        f"Xin chào {customer.name},", "",
        f"TechShop đã nhận đơn hàng {order.order_id} của bạn.", "",
        *lines, f"Tổng cộng: {vnd(total)}", "",
        "Bạn có thể xem tình trạng xác nhận và giao hàng trong mục Đơn hàng của tôi trên TechShop.",
    ]))
    return message


def _send_email(settings: OrderEmailSettings, message: EmailMessage) -> None:
    context = ssl.create_default_context()
    implicit_tls = settings.port == 465
    if implicit_tls:
        client = smtplib.SMTP_SSL(settings.host, settings.port, timeout=15, context=context)
    else:
        client = smtplib.SMTP(settings.host, settings.port, timeout=15)
    with client:
        if not implicit_tls:
            client.starttls(context=context)
        if settings.username:
            client.login(settings.username, settings.password)
        client.send_message(message)


def send_next_order_receipt(engine: Engine, settings: OrderEmailSettings) -> bool:
    now = int(time.time())
    with Session(engine) as db:
        # Claim one receipt before SMTP so another worker cannot send it concurrently.
        db.exec(text("BEGIN IMMEDIATE"))
        receipt = db.exec(select(OrderReceiptTable).where(
            OrderReceiptTable.sent_at.is_(None), OrderReceiptTable.next_attempt_at <= now,
        ).order_by(OrderReceiptTable.next_attempt_at, OrderReceiptTable.order_id).limit(1)).first()
        if receipt is None:
            return False
        order_id = receipt.order_id
        receipt.next_attempt_at = now + RETRY_DELAY_SECONDS
        order = db.get(OrderTable, order_id)
        customer = db.get(UserTable, order.user_id) if order else None
        message = _receipt_message(settings, order, customer) if order and customer else None
        db.commit()

    if message is None:
        logger.warning("Order receipt waiting for its order or customer record (%s).", order_id)
        return True

    try:
        _send_email(settings, message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.warning("Order receipt %s will be retried (%s).", order_id, type(exc).__name__)
        return True

    with Session(engine) as db:
        receipt = db.get(OrderReceiptTable, order_id)
        receipt.sent_at = int(time.time())
        db.commit()
    return True


async def run_order_receipts(engine: Engine, settings: OrderEmailSettings) -> None:
    while True:
        try:
            if await to_thread.run_sync(send_next_order_receipt, engine, settings):
                continue
        except Exception as exc:
            logger.warning("Order receipt worker will retry (%s).", type(exc).__name__)
        await sleep(10)
