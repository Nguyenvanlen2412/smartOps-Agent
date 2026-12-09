import pytest
from sqlmodel import Session

from mock_api.models import ProductTable


@pytest.fixture
def catalog(api_client, isolated_api_db):
    with Session(isolated_api_db) as db:
        for product_id, category, price, stock in [
            ("CAT-01", "Laptops", 15_000_000, 4),
            ("CAT-02", "Laptops", 20_000_000, 1),
            ("CAT-03", "Laptops", 20_000_000, 2),
            ("CAT-04", "Laptops", 17_000_000, 0),
            ("CAT-05", "Laptops", 20_000_001, 3),
            ("CAT-06", "Laptops", 14_999_999, 2),
            ("CAT-07", "Test Workstations", 15_000_000, 2),
        ]:
            db.add(ProductTable(
                product_id=product_id, name=f"Catalog entry {product_id}", category=category,
                price_vnd=price, stock_quantity=stock, description="Catalog filter fixture",
            ))
        db.commit()
    return api_client


def test_catalog_filters_combine_with_inclusive_bounds(catalog):
    filters = {
        "query": "filter fixture", "category": "laptops", "min_price": 15_000_000,
        "max_price": 20_000_000, "in_stock": True, "sort": "price_asc",
    }

    response = catalog.get("/products", params=filters)
    assert response.status_code == 200
    assert [product["product_id"] for product in response.json()] == ["CAT-01", "CAT-02", "CAT-03"]

    response = catalog.get("/products", params={**filters, "sort": "price_desc"})
    assert response.status_code == 200
    assert [product["product_id"] for product in response.json()] == ["CAT-02", "CAT-03", "CAT-01"]

    response = catalog.get("/products", params={**filters, "in_stock": False})
    assert response.status_code == 200
    assert [product["product_id"] for product in response.json()] == ["CAT-04"]


def test_catalog_pagination_reports_filtered_total(catalog):
    filters = {
        "query": "filter fixture", "category": "Laptops", "min_price": 20_000_000,
        "max_price": 20_000_000, "sort": "price_asc", "limit": 1,
    }
    for offset, expected_ids in [(0, ["CAT-02"]), (1, ["CAT-03"]), (2, [])]:
        response = catalog.get(
            "/products", params={**filters, "offset": offset}, headers={"Origin": "http://localhost:3000"},
        )
        assert response.status_code == 200
        assert response.headers["X-Total-Count"] == "2"
        assert "X-Total-Count" in response.headers["Access-Control-Expose-Headers"]
        assert [product["product_id"] for product in response.json()] == expected_ids


def test_catalog_categories_are_distinct_and_sorted(catalog):
    response = catalog.get("/products/categories")
    assert response.status_code == 200
    categories = response.json()
    assert categories == sorted(set(categories))
    assert {"Laptops", "Test Workstations"} <= set(categories)


@pytest.mark.parametrize("params", [
    {"min_price": -1},
    {"min_price": 20_000_000, "max_price": 15_000_000},
    {"max_price": 2**63},
    {"sort": "name_asc"},
    {"limit": 101},
    {"offset": -1},
])
def test_invalid_catalog_parameters_return_422(api_client, params):
    assert api_client.get("/products", params=params).status_code == 422
