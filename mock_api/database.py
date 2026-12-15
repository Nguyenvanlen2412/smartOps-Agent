# mock_api/database.py
import os
from sqlalchemy import inspect
from sqlmodel import SQLModel, create_engine, Session

from mock_api.models import AuthAccountTable, OrderItemTable, OrderTable

# Set SQLite database file path in mock_api directory
base_dir = os.path.dirname(os.path.abspath(__file__))
sqlite_file_name = "smartops.db"
sqlite_url = f"sqlite:///{os.path.join(base_dir, sqlite_file_name)}"

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, echo=False, connect_args=connect_args)


def init_db():
    """Create tables and apply additive upgrades to existing SQLite databases."""
    with engine.begin() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        SQLModel.metadata.create_all(connection)
        schema = inspect(connection)
        columns = schema.get_columns(AuthAccountTable.__tablename__)
        if not any(column["name"] == "is_active" for column in columns):
            connection.exec_driver_sql(
                "ALTER TABLE auth_accounts ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"
            )
        item_columns = schema.get_columns(OrderItemTable.__tablename__)
        if not any(column["name"] == "product_id" for column in item_columns):
            connection.exec_driver_sql(
                "ALTER TABLE order_items ADD COLUMN product_id VARCHAR REFERENCES products (product_id)"
            )
        order_columns = schema.get_columns(OrderTable.__tablename__)
        if not any(column["name"] == "contact_phone" for column in order_columns):
            connection.exec_driver_sql("ALTER TABLE orders ADD COLUMN contact_phone VARCHAR")


def get_db():
    """FastAPI Dependency for database sessions."""
    with Session(engine) as session:
        yield session
