from typing import Literal
from langchain_core.tools import tool

from agent.api_client import api_request


@tool
def search_products_tool(
    query: str | None = None,
    category: str | None = None,
    min_price: int | None = None,
    max_price: int | None = None,
    in_stock: bool | None = None,
    sort: Literal["price_asc", "price_desc"] | None = None,
    limit: int | None = None,
    offset: int | None = None,
) -> str:
    """Search the TechShop catalog by keyword, category, and inclusive price bounds in VND.

    Set in_stock to true for available products, false for out-of-stock products,
    or omit it for all products. Sort by price_asc or price_desc. Set limit (1 to
    100) and offset to page through results, or omit both to see all matches.
    """
    try:
        params = {
            "query": query,
            "category": category,
            "min_price": min_price,
            "max_price": max_price,
            "in_stock": in_stock,
            "sort": sort,
            "limit": limit,
            "offset": offset,
        }

        r = api_request("GET", "/products", params={key: value for key, value in params.items() if value is not None})
        if r.status_code != 200:
            return "Could not search products at this time."
        products = r.json()
        total = r.headers.get("X-Total-Count", str(len(products)))
        if not products:
            if offset and total != "0":
                return f"No products at offset {offset}. {total} products match the filters."
            filter_desc = f" matching '{query or category}'" if (query or category) else ""
            return f"No products found{filter_desc}."

        if total == str(len(products)):
            lines = [f"Found {total} matching product(s):"]
        else:
            lines = [f"Showing {len(products)} of {total} matching product(s) at offset {offset or 0}:"]
        for p in products:
            lines.append(
                f"- Product ID: {p['product_id']} | Name: {p['name']} | Category: {p['category']} | "
                f"Price: {p['price_vnd']:,} VND | Stock: {p['stock_quantity']} units | Warranty: {p['warranty_months']} months"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"Error searching products: {str(e)}"


@tool
def get_product_details_tool(product_id: str) -> str:
    """Use this tool to get full specifications, description, and stock details for a specific product ID (e.g., 'PROD-001')."""
    try:
        r = api_request("GET", f"/products/{product_id}")
        if r.status_code != 200:
            return f"Product ID '{product_id}' not found."
        p = r.json()
        return (
            f"Product ID: {p['product_id']}\n"
            f"Name: {p['name']}\n"
            f"Category: {p['category']}\n"
            f"Price (VND): {p['price_vnd']:,} VND\n"
            f"Stock Available: {p['stock_quantity']} units\n"
            f"Warranty: {p['warranty_months']} months\n"
            f"Description: {p['description']}"
        )
    except Exception as e:
        return f"Error retrieving product details: {str(e)}"
