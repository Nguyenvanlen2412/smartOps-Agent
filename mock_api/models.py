# mock_api/models.py
from enum import Enum

from sqlalchemy import true
from sqlmodel import SQLModel, Field, Relationship
from typing import Optional, List

AWAITING_CONFIRMATION = "Awaiting Confirmation"


class UserTable(SQLModel, table=True):
    __tablename__ = "users"

    user_id: str = Field(primary_key=True)
    name: str
    email: str


class Role(str, Enum):
    USER = "user"
    ADMIN = "admin"


class AuthAccountTable(SQLModel, table=True):
    __tablename__ = "auth_accounts"

    user_id: str = Field(primary_key=True, foreign_key="users.user_id")
    password_hash: str
    role: Role = Field(default=Role.USER)
    is_active: bool = Field(default=True, sa_column_kwargs={"server_default": true()})


class AuthSessionTable(SQLModel, table=True):
    __tablename__ = "auth_sessions"

    session_id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="auth_accounts.user_id", index=True)
    expires_at: int = Field(index=True)


class OrderActionTable(SQLModel, table=True):
    __tablename__ = "order_actions"

    action_id: str = Field(primary_key=True)
    user_id: str = Field(foreign_key="users.user_id")
    session_id: str
    confirmation_hash: str
    payload_json: str
    expires_at: int = Field(index=True)
    expected_status: str | None = None
    expected_address: str | None = None
    result_json: str | None = None


class ProductTable(SQLModel, table=True):
    __tablename__ = "products"

    product_id: str = Field(primary_key=True)
    name: str
    category: str
    price_vnd: int
    stock_quantity: int
    description: str
    warranty_months: int = Field(default=12)
    image_url: Optional[str] = None


class OrderItemTable(SQLModel, table=True):
    __tablename__ = "order_items"

    id: Optional[int] = Field(default=None, primary_key=True)
    order_id: str = Field(foreign_key="orders.order_id")
    product_id: str | None = Field(default=None, foreign_key="products.product_id")
    name: str
    quantity: int
    price_vnd: int

    order: Optional["OrderTable"] = Relationship(back_populates="items")


class OrderTable(SQLModel, table=True):
    __tablename__ = "orders"

    order_id: str = Field(primary_key=True)
    customer: str
    user_id: str
    status: str
    payment: str
    order_date: str
    estimated_delivery: Optional[str] = None
    delivered_date: Optional[str] = None
    carrier: Optional[str] = None
    tracking_number: Optional[str] = None
    delivery_address: Optional[str] = None
    contact_phone: str | None = None
    shipping_method: str = Field(default="Standard", sa_column_kwargs={"server_default": "Standard"})
    shipping_fee_vnd: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    note: Optional[str] = None
    return_reason: Optional[str] = None
    return_status: Optional[str] = None
    refund_method: Optional[str] = None
    estimated_refund_date: Optional[str] = None
    cancellation_reason: Optional[str] = None
    refund_status: Optional[str] = None

    items: List[OrderItemTable] = Relationship(
        back_populates="order", sa_relationship_kwargs={"cascade": "all, delete-orphan"}
    )


class OrderReceiptTable(SQLModel, table=True):
    __tablename__ = "order_receipts"

    order_id: str = Field(primary_key=True, foreign_key="orders.order_id")
    next_attempt_at: int = Field(default=0, index=True)
    sent_at: int | None = None


class TransactionTable(SQLModel, table=True):
    __tablename__ = "transactions"

    transaction_id: str = Field(primary_key=True)
    user_id: str
    amount_vnd: int
    payment_method: str
    status: str
    timestamp: str
    linked_order: Optional[str] = None
    bank_reference: Optional[str] = None
    note: Optional[str] = None


class TicketTable(SQLModel, table=True):
    __tablename__ = "tickets"

    ticket_id: str = Field(primary_key=True)
    user_id: str
    user_name: Optional[str] = None
    issue: str
    priority: Optional[str] = None
    status: str = Field(default="open")
    assigned_to: Optional[str] = None
    created: Optional[str] = None
    created_at: Optional[str] = None
    last_update: Optional[str] = None
    resolution: Optional[str] = None
