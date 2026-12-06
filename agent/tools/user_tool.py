from langchain_core.tools import tool

from agent.api_client import api_request


@tool
def get_user_summary_tool(user_id: str | None = None) -> str:
    """Get the signed-in customer's profile, active orders, and open tickets. Admins can provide a customer user ID."""
    try:
        path = f"/users/{user_id}/summary" if user_id else "/users/me/summary"
        r = api_request("GET", path)
        if r.status_code != 200:
            return f"User ID '{user_id}' not found." if user_id else "Could not find your profile."
        data = r.json()
        active_orders = ", ".join(data.get("active_orders", [])) or "None"
        open_tickets = ", ".join(data.get("open_tickets", [])) or "None"
        return (
            f"User Profile for {data['name']} (ID: {data['user_id']}):\n"
            f"- Email: {data['email']}\n"
            f"- Total Orders Placed: {data['total_orders']}\n"
            f"- Active Orders ({data['active_orders_count']}): {active_orders}\n"
            f"- Open Tickets ({data['open_tickets_count']}): {open_tickets}"
        )
    except Exception as e:
        return f"Error fetching user summary: {str(e)}"
