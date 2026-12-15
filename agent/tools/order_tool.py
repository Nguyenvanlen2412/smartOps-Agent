from langchain_core.tools import tool

from agent.api_client import api_request
from agent.order_confirmation import queue_order_preview


@tool("check_order_status")
def check_order_status_tool(order_id: str) -> str:
    """Use this tool to check the status of an order. The input should be the order ID (e.g., 'VN1024')."""
    try:
        r = api_request("GET", f"/orders/{order_id}")
        if r.status_code != 200:
            return (
                f"Sorry, I couldn't find any information for Order ID '{order_id}'. "
                "Please double-check the ID and try again."
            )
        order = r.json()
        items_str = ", ".join([f"{item['name']} (x{item['quantity']})" for item in order.get('items', [])])
        return (
            f"Order ID: {order_id}\n"
            f"Customer: {order['customer']}\n"
            f"User ID: {order['user_id']}\n"
            f"Status: {order['status']}\n"
            f"Items: {items_str}\n"
            f"Order Date: {order['order_date']}\n"
            f"Estimated Delivery: {order.get('estimated_delivery') or 'N/A'}\n"
            f"Delivery Address: {order.get('delivery_address') or 'N/A'}\n"
            f"Payment: {order['payment']}"
        )
    except Exception as e:
        return f"Error checking order: {str(e)}"


@tool
def list_user_orders_tool(user_id: str | None = None) -> str:
    """List the signed-in customer's orders. Admins can provide a customer user ID."""
    try:
        path = f"/orders/user/{user_id}" if user_id else "/orders/me"
        customer = f"User ID '{user_id}'" if user_id else "your account"
        r = api_request("GET", path)
        if r.status_code != 200:
            return f"Could not find orders for {customer}."
        orders = r.json()
        if not orders:
            return f"No orders found for {customer}."

        lines = [f"Found {len(orders)} order(s) for {customer}:"]
        for o in orders:
            items_summary = ", ".join([f"{i['name']} (x{i['quantity']})" for i in o.get('items', [])])
            lines.append(
                f"- Order ID: {o['order_id']} | Status: {o['status']} | Date: {o['order_date']} | Items: {items_summary}"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing user orders: {str(e)}"


def _prepare_order_change(payload: dict) -> str:
    try:
        response = api_request("POST", "/order-actions/preview", json=payload)
        if response.status_code != 201:
            detail = response.json().get("detail", response.text)
            return f"Could not prepare the order change: {detail}"
        queue_order_preview(response.json())
        return "Order change prepared. Waiting for the customer to confirm it in the client."
    except Exception as e:
        return f"Error preparing order change: {str(e)}"


@tool
def cancel_order_tool(order_id: str, reason: str = "Customer requested cancellation") -> str:
    """Prepare cancellation of an order in Awaiting Confirmation, Pending Payment, or Processing."""
    return _prepare_order_change({"action": "cancel", "order_id": order_id, "reason": reason})


@tool
def update_delivery_address_tool(order_id: str, new_address: str) -> str:
    """Prepare a delivery address change for customer confirmation."""
    return _prepare_order_change({"action": "update_address", "order_id": order_id, "new_address": new_address})


@tool
def request_order_return_tool(order_id: str, reason: str, refund_method: str = "Original payment method") -> str:
    """Prepare a return request for customer confirmation."""
    return _prepare_order_change({
        "action": "return", "order_id": order_id, "reason": reason, "refund_method": refund_method,
    })


@tool
def create_order_tool(
    product_id: str, delivery_address: str, contact_phone: str,
    quantity: int = 1, payment: str = "VNPay QR",
) -> str:
    """Prepare checkout with a catalog product ID, delivery address, and the customer's delivery phone number."""
    return _prepare_order_change({
        "action": "create",
        "items": [{"product_id": product_id, "quantity": quantity}],
        "payment": payment,
        "delivery_address": delivery_address,
        "contact_phone": contact_phone,
    })
