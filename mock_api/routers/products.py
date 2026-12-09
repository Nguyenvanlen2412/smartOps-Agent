from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, text
from sqlmodel import Session, select, col

from mock_api.database import get_db
from mock_api.models import ProductTable

MAX_SQLITE_INTEGER = 2**63 - 1

router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


@router.get("", summary="Search or list products")
def search_products(
    response: Response,
    query: str | None = Query(None, description="Search product names and descriptions"),
    category: str | None = Query(None, description="Filter by category"),
    min_price: int | None = Query(None, ge=0, le=MAX_SQLITE_INTEGER, description="Minimum price in VND, inclusive"),
    max_price: int | None = Query(None, ge=0, le=MAX_SQLITE_INTEGER, description="Maximum price in VND, inclusive"),
    in_stock: bool | None = Query(None, description="True for in-stock products, false for out-of-stock products"),
    sort: Literal["price_asc", "price_desc"] | None = Query(None, description="Sort by price"),
    limit: int | None = Query(None, ge=1, le=100, description="Maximum number of products to return"),
    offset: int = Query(0, ge=0, le=MAX_SQLITE_INTEGER, description="Number of matching products to skip"),
    db: Session = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(status_code=422, detail="min_price must be less than or equal to max_price.")

    filters = []
    price = col(ProductTable.price_vnd)
    if category:
        filters.append(col(ProductTable.category).ilike(f"%{category}%"))
    if query:
        filters.append(
            col(ProductTable.name).ilike(f"%{query}%") | col(ProductTable.description).ilike(f"%{query}%")
        )
    if min_price is not None:
        filters.append(price >= min_price)
    if max_price is not None:
        filters.append(price <= max_price)
    if in_stock is not None:
        stock = col(ProductTable.stock_quantity)
        filters.append(stock > 0 if in_stock else stock <= 0)

    statement = select(ProductTable).where(*filters)
    if sort == "price_asc":
        statement = statement.order_by(price.asc())
    elif sort == "price_desc":
        statement = statement.order_by(price.desc())
    statement = statement.order_by(col(ProductTable.product_id))

    if limit is not None or offset:
        # Read the total and page from the same SQLite snapshot.
        db.exec(text("BEGIN"))
        total = db.exec(select(func.count()).select_from(ProductTable).where(*filters)).one()
        products = db.exec(statement.offset(offset).limit(limit)).all()
    else:
        products = db.exec(statement).all()
        total = len(products)

    response.headers["X-Total-Count"] = str(total)
    return [prod.model_dump() for prod in products]


@router.get("/categories", summary="List product categories")
def list_categories(db: Session = Depends(get_db)) -> list[str]:
    category = col(ProductTable.category)
    return list(db.exec(select(category).distinct().order_by(category)).all())


@router.get("/{product_id}", summary="Get product details")
def get_product(product_id: str, db: Session = Depends(get_db)):
    clean_id = product_id.strip().upper()
    statement = select(ProductTable).where(ProductTable.product_id == clean_id)
    product = db.exec(statement).first()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product ID '{product_id}' not found."
        )
    return product.model_dump()
