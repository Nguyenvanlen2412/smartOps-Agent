import hashlib
import json
import random
import re
import secrets
import time
from collections import Counter
from datetime import datetime, timedelta
from typing import Annotated, Literal, Optional, List

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, RootModel, StringConstraints, field_validator
from sqlalchemy import delete, text
from sqlmodel import Session, select

from mock_api.auth import CurrentUser, Principal, require_admin, require_owner, unauthorized
from mock_api.database import get_db
from mock_api.models import (
    AWAITING_CONFIRMATION, AuthSessionTable, OrderActionTable, OrderItemTable,
    OrderReceiptTable, OrderTable, ProductTable, TransactionTable,
)


ShippingMethod = Literal["Standard", "Express", "Same-Day"]
FREE_SHIPPING_THRESHOLD_VND = 500_000
SHIPPING_FEES_VND: dict[str, int] = {
    "Standard": 30_000,
    "Express": 60_000,
    "Same-Day": 90_000,
}


def calculate_shipping_fee(subtotal_vnd: int, shipping_method: str) -> int:
    if shipping_method == "Standard" and subtotal_vnd >= FREE_SHIPPING_THRESHOLD_VND:
        return 0
    return SHIPPING_FEES_VND.get(shipping_method, 30_000)


class CreateOrderItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1)]
    quantity: int = Field(gt=0, strict=True)


class CreateOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: List[CreateOrderItem] = Field(min_length=1)
    payment: str
    contact_phone: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=32)]
    delivery_address: Optional[str] = None
    shipping_method: ShippingMethod = "Standard"
    note: Optional[str] = None
    user_id: Optional[str] = None

    @field_validator("contact_phone")
    @classmethod
    def normalize_contact_phone(cls, value: str) -> str:
        number = re.sub(r"[ .()-]", "", value)
        if not re.fullmatch(r"\+?[0-9]{8,15}", number):
            raise ValueError("Enter a delivery phone number with 8 to 15 digits and an optional leading +.")
        return number


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = "Customer requested cancellation"


class UpdateAddressRequest(BaseModel):
    new_address: str


class ReturnOrderRequest(BaseModel):
    reason: str
    refund_method: Optional[str] = "Original payment method"


class CreateOrderAction(CreateOrderRequest):
    action: Literal["create"] = "create"


class CancelOrderAction(CancelOrderRequest):
    action: Literal["cancel"] = "cancel"
    order_id: str


class UpdateAddressAction(UpdateAddressRequest):
    action: Literal["update_address"] = "update_address"
    order_id: str


class ReturnOrderAction(ReturnOrderRequest):
    action: Literal["return"] = "return"
    order_id: str


OrderAction = CreateOrderAction | CancelOrderAction | UpdateAddressAction | ReturnOrderAction


class OrderActionRequest(RootModel[Annotated[OrderAction, Field(discriminator="action")]]):
    pass


class OrderActionPreview(BaseModel):
    action_id: str
    confirmation_token: str
    expires_at: int
    change: dict


class ConfirmOrderAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_token: str = Field(min_length=1, max_length=128)


def _prevent_caching(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


private_response = Depends(_prevent_caching)
router = APIRouter(
    prefix="/orders",
    tags=["Orders"]
)
actions_router = APIRouter(prefix="/order-actions", tags=["Order actions"], dependencies=[private_response])
PREVIEW_LIFETIME_SECONDS = 300


def format_order(order: OrderTable) -> dict:
    """Format OrderTable instance with explicit dict representation and items."""
    subtotal_vnd = sum(item.quantity * item.price_vnd for item in order.items)
    shipping_fee_vnd = order.shipping_fee_vnd or 0
    return {
        "order_id": order.order_id,
        "customer": order.customer,
        "user_id": order.user_id,
        "status": order.status,
        "payment": order.payment,
        "order_date": order.order_date,
        "estimated_delivery": order.estimated_delivery,
        "delivered_date": order.delivered_date,
        "carrier": order.carrier,
        "tracking_number": order.tracking_number,
        "delivery_address": order.delivery_address,
        "contact_phone": order.contact_phone,
        "shipping_method": order.shipping_method,
        "shipping_fee_vnd": shipping_fee_vnd,
        "subtotal_vnd": subtotal_vnd,
        "note": order.note,
        "return_reason": order.return_reason,
        "return_status": order.return_status,
        "refund_method": order.refund_method,
        "estimated_refund_date": order.estimated_refund_date,
        "cancellation_reason": order.cancellation_reason,
        "refund_status": order.refund_status,
        "total_vnd": subtotal_vnd + shipping_fee_vnd,
        "items": [
            {"product_id": item.product_id, "name": item.name, "quantity": item.quantity, "price_vnd": item.price_vnd}
            for item in order.items
        ]
    }


def _checkout_products(items: list[CreateOrderItem], db: Session) -> list[tuple[ProductTable, int]]:
    quantities: Counter[str] = Counter()
    for item in items:
        quantities[item.product_id] += item.quantity

    products = []
    for product_id, quantity in quantities.items():
        product = db.get(ProductTable, product_id)
        if product is None:
            raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found.")
        if product.stock_quantity < quantity:
            raise HTTPException(
                status_code=409, detail=f"Insufficient stock for '{product.name}'. Available: {product.stock_quantity}.",
            )
        if product.price_vnd < 0:
            raise HTTPException(status_code=409, detail=f"Product '{product.name}' has an invalid catalog price.")
        products.append((product, quantity))
    return products


def _checkout_lines(products: list[tuple[ProductTable, int]]) -> list[dict]:
    return [
        {"product_id": product.product_id, "name": product.name, "quantity": quantity, "price_vnd": product.price_vnd}
        for product, quantity in products
    ]


def _create_order(
    body: CreateOrderRequest, actor: Principal, db: Session, products: list[tuple[ProductTable, int]],
) -> OrderTable:
    # Generate unique ID with fallback check
    while True:
        order_id = f"VN{random.randint(1000, 9999)}"
        if not db.exec(select(OrderTable).where(OrderTable.order_id == order_id)).first():
            break

    now_dt = datetime.now()
    today_str = now_dt.strftime("%Y-%m-%d")
    subtotal_vnd = sum(product.price_vnd * quantity for product, quantity in products)
    shipping_fee_vnd = calculate_shipping_fee(subtotal_vnd, body.shipping_method)
    total_vnd = subtotal_vnd + shipping_fee_vnd
    new_order = OrderTable(
        order_id=order_id,
        customer=actor.name,
        user_id=actor.user_id,
        status=AWAITING_CONFIRMATION,
        payment=body.payment,
        order_date=today_str,
        delivery_address=body.delivery_address,
        contact_phone=body.contact_phone,
        shipping_method=body.shipping_method,
        shipping_fee_vnd=shipping_fee_vnd,
        note=body.note
    )
    db.add(new_order)

    for product, quantity in products:
        product.stock_quantity -= quantity
        db.add(OrderItemTable(
            order_id=order_id,
            product_id=product.product_id,
            name=product.name,
            quantity=quantity,
            price_vnd=product.price_vnd,
        ))

    is_cod = "cod" in body.payment.lower() or "cash" in body.payment.lower()
    while True:
        txn_id = f"TXN-{now_dt.strftime('%Y%m%d')}-{secrets.randbelow(90000) + 10000}"
        if db.get(TransactionTable, txn_id) is None:
            break
    db.add(TransactionTable(
        transaction_id=txn_id,
        user_id=actor.user_id,
        amount_vnd=total_vnd,
        payment_method=body.payment,
        status="Pending" if is_cod else "Completed",
        timestamp=now_dt.isoformat(timespec="seconds"),
        linked_order=order_id,
        note="Payable upon delivery" if is_cod else "Simulated storefront payment authorized",
    ))

    return new_order


@router.get("/user/{user_id}", summary="Get all orders for a customer")
def list_user_orders(user_id: str, actor: CurrentUser, db: Session = Depends(get_db)):
    clean_id = user_id.strip().upper()
    require_owner(actor, clean_id, detail="Customer not found.", allow_admin=True)
    orders = db.exec(select(OrderTable).where(OrderTable.user_id == clean_id)).all()
    return [format_order(o) for o in orders]


@router.get("/me", summary="Get orders for the signed-in customer", dependencies=[private_response])
def list_my_orders(actor: CurrentUser, db: Session = Depends(get_db)):
    return list_user_orders(actor.user_id, actor, db)


@router.get(
    "/admin/pending", summary="List orders awaiting staff approval", dependencies=[Depends(require_admin), private_response],
)
def list_pending_orders(db: Session = Depends(get_db)):
    statement = select(OrderTable).where(OrderTable.status == AWAITING_CONFIRMATION)
    orders = db.exec(statement.order_by(OrderTable.order_date, OrderTable.order_id)).all()
    return [format_order(order) for order in orders]


@router.post(
    "/admin/{order_id}/approve", summary="Approve a new order", dependencies=[Depends(require_admin), private_response],
)
def approve_order(order_id: str, db: Session = Depends(get_db)):
    db.exec(text("BEGIN IMMEDIATE"))
    order = db.get(OrderTable, order_id.strip().upper())
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found.")
    if order.status == "Processing":
        return format_order(order)
    if order.status != AWAITING_CONFIRMATION:
        raise HTTPException(status_code=409, detail="This order is no longer awaiting staff approval.")

    order.status = "Processing"
    result = format_order(order)
    db.commit()
    return result


def _get_accessible_order(
    order_id: str, actor: Principal, db: Session, *, allow_admin: bool = False,
) -> OrderTable:
    order = db.get(OrderTable, order_id.strip().upper())
    not_found = f"Order ID '{order_id}' not found in our system."
    if not order:
        raise HTTPException(status_code=404, detail=not_found)
    require_owner(actor, order.user_id, detail=not_found, allow_admin=allow_admin)
    return order


@router.get("/{order_id}", summary="Get order details by ID", dependencies=[private_response])
def get_order(order_id: str, actor: CurrentUser, db: Session = Depends(get_db)):
    return format_order(_get_accessible_order(order_id, actor, db, allow_admin=True))


def _validate_action(
    action: OrderAction, actor: Principal, db: Session, preview: OrderActionTable | None = None,
) -> OrderTable | None:
    if isinstance(action, CreateOrderAction):
        if action.user_id is not None:
            require_owner(actor, action.user_id.strip().upper(), detail="Customer not found.")
        return None

    order = _get_accessible_order(action.order_id, actor, db)
    if preview is not None and (
        order.status != preview.expected_status
        or (isinstance(action, UpdateAddressAction) and order.delivery_address != preview.expected_address)
    ):
        raise HTTPException(status_code=409, detail="The order changed. Prepare a new preview.")
    if isinstance(action, CancelOrderAction) and order.status not in {AWAITING_CONFIRMATION, "Pending Payment", "Processing"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Order '{order.order_id}' cannot be cancelled as its current status is '{order.status}'.",
        )
    if isinstance(action, UpdateAddressAction) and order.status in {"Delivered", "Cancelled", "Return Requested"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot update delivery address for order with status '{order.status}'."
        )
    if isinstance(action, ReturnOrderAction) and order.status not in {"Delivered", "Shipped", "In Transit"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot initiate return for order with status '{order.status}'."
        )
    return order


def _preview_action(action: OrderAction, actor: Principal, db: Session) -> OrderActionPreview:
    db.exec(text("BEGIN IMMEDIATE"))
    order = _validate_action(action, actor, db)
    payload = action.model_dump(mode="json")
    change = {key: value for key, value in payload.items() if key != "user_id"}
    if isinstance(action, CreateOrderAction):
        products = _checkout_products(action.items, db)
        lines = _checkout_lines(products)
        subtotal_vnd = sum(product.price_vnd * quantity for product, quantity in products)
        shipping_fee_vnd = calculate_shipping_fee(subtotal_vnd, action.shipping_method)
        payload["checkout_quote"] = lines
        change["items"] = lines
        change["subtotal_vnd"] = subtotal_vnd
        change["shipping_method"] = action.shipping_method
        change["shipping_fee_vnd"] = shipping_fee_vnd
        change["total_vnd"] = subtotal_vnd + shipping_fee_vnd
    elif order is not None:
        change["order_id"] = order.order_id
        change["current_status"] = order.status
        if isinstance(action, UpdateAddressAction):
            change["current_address"] = order.delivery_address

    now = int(time.time())
    db.exec(delete(OrderActionTable).where(OrderActionTable.expires_at <= now))
    action_id = secrets.token_urlsafe(18)
    confirmation_token = secrets.token_urlsafe(32)
    expires_at = now + PREVIEW_LIFETIME_SECONDS
    db.add(OrderActionTable(
        action_id=action_id,
        user_id=actor.user_id,
        session_id=actor.session_id,
        confirmation_hash=hashlib.sha256(confirmation_token.encode()).hexdigest(),
        payload_json=json.dumps(payload),
        expires_at=expires_at,
        expected_status=order.status if order else None,
        expected_address=order.delivery_address if order and isinstance(action, UpdateAddressAction) else None,
    ))
    db.commit()
    return OrderActionPreview(
        action_id=action_id, confirmation_token=confirmation_token, expires_at=expires_at, change=change,
    )


@actions_router.post("/preview", status_code=201)
def preview_order_action(body: OrderActionRequest, actor: CurrentUser, db: Session = Depends(get_db)) -> OrderActionPreview:
    return _preview_action(body.root, actor, db)


@actions_router.post("/{action_id}/confirm")
def confirm_order_action(
    action_id: str, body: ConfirmOrderAction, request: Request, actor: CurrentUser, db: Session = Depends(get_db),
):
    # Lock validation, order writes and recording the result into one transaction.
    db.exec(text("BEGIN IMMEDIATE"))
    now = int(time.time())
    session = db.get(AuthSessionTable, actor.session_id)
    if session is None or session.expires_at <= now:
        raise unauthorized()

    preview = db.get(OrderActionTable, action_id)
    if preview is None or preview.user_id != actor.user_id or preview.session_id != actor.session_id:
        raise HTTPException(status_code=404, detail="Order action not found.")
    token_hash = hashlib.sha256(body.confirmation_token.encode()).hexdigest()
    if not secrets.compare_digest(preview.confirmation_hash, token_hash):
        raise HTTPException(status_code=403, detail="Invalid order confirmation token.")
    if preview.expires_at <= now:
        raise HTTPException(status_code=410, detail="This preview expired. Prepare a new preview.")
    if preview.result_json is not None:
        return json.loads(preview.result_json)

    payload = json.loads(preview.payload_json)
    quote = payload.pop("checkout_quote", None)
    if payload["action"] == "create" and (quote is None or not payload.get("contact_phone")):
        raise HTTPException(status_code=409, detail="Prepare a new checkout preview with catalog IDs and a delivery phone number.")
    action = OrderActionRequest.model_validate(payload).root
    order = _validate_action(action, actor, db, preview)
    if isinstance(action, CreateOrderAction):
        products = _checkout_products(action.items, db)
        if _checkout_lines(products) != quote:
            raise HTTPException(status_code=409, detail="The catalog changed. Prepare a new checkout preview.")
        order = _create_order(action, actor, db, products)
        if request.app.state.order_email_settings is not None:
            db.flush()
            db.add(OrderReceiptTable(order_id=order.order_id))
    elif isinstance(action, CancelOrderAction):
        order.status = "Cancelled"
        order.cancellation_reason = action.reason
        order.refund_status = "Refund process initiated"
        for item in order.items:
            if item.product_id is not None:
                product = db.get(ProductTable, item.product_id)
                if product is not None:
                    product.stock_quantity += item.quantity
    elif isinstance(action, UpdateAddressAction):
        order.delivery_address = action.new_address
    else:
        order.status = "Return Requested"
        order.return_reason = action.reason
        order.return_status = "Approved – Awaiting pickup"
        order.refund_method = action.refund_method
        order.estimated_refund_date = (datetime.now() + timedelta(days=5)).strftime("%Y-%m-%d")

    db.flush()
    result = format_order(order)
    preview.result_json = json.dumps(result)
    preview.expires_at = session.expires_at
    db.commit()
    return result


@router.post("", summary="Prepare a checkout preview", status_code=202, dependencies=[private_response])
def create_order(body: CreateOrderRequest, actor: CurrentUser, db: Session = Depends(get_db)) -> OrderActionPreview:
    return _preview_action(CreateOrderAction(**body.model_dump()), actor, db)


@router.post(
    "/{order_id}/cancel", summary="Prepare an order cancellation preview", status_code=202,
    dependencies=[private_response],
)
def cancel_order(order_id: str, body: CancelOrderRequest, actor: CurrentUser, db: Session = Depends(get_db)) -> OrderActionPreview:
    return _preview_action(CancelOrderAction(order_id=order_id, **body.model_dump()), actor, db)


@router.patch(
    "/{order_id}/address", summary="Prepare an order address change preview", status_code=202,
    dependencies=[private_response],
)
def update_delivery_address(order_id: str, body: UpdateAddressRequest, actor: CurrentUser, db: Session = Depends(get_db)) -> OrderActionPreview:
    return _preview_action(UpdateAddressAction(order_id=order_id, **body.model_dump()), actor, db)


@router.post(
    "/{order_id}/return", summary="Prepare an order return preview", status_code=202,
    dependencies=[private_response],
)
def request_order_return(order_id: str, body: ReturnOrderRequest, actor: CurrentUser, db: Session = Depends(get_db)) -> OrderActionPreview:
    return _preview_action(ReturnOrderAction(order_id=order_id, **body.model_dump()), actor, db)
