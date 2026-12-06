from typing import Optional
from langchain_core.tools import tool

from agent.api_client import api_request


@tool("create_ticket")
def create_ticket_tool(issue: str) -> str:
    """Create a support ticket for the signed-in customer using the issue description."""
    try:
        r = api_request("POST", "/tickets", json={"issue": issue})
        if r.status_code != 200:
            return (
                f"Failed to create ticket. Status: {r.status_code} "
                f"Response: {r.text}"
            )
        data = r.json()
        ticket_id = data.get("ticket_id")
        if not ticket_id:
            return "Error: No ticket ID in response"
        return f"Support ticket {ticket_id} has been created for user {data['user_id']}."
    except Exception as e:
        return f"Error creating ticket: {str(e)}"


@tool
def list_user_tickets_tool(user_id: str | None = None) -> str:
    """List the signed-in customer's support tickets. Admins can provide a customer user ID."""
    try:
        path = f"/tickets/user/{user_id}" if user_id else "/tickets/me"
        customer = f"User ID '{user_id}'" if user_id else "your account"
        r = api_request("GET", path)
        if r.status_code != 200:
            return f"Could not find support tickets for {customer}."
        tickets = r.json()
        if not tickets:
            return f"No support tickets found for {customer}."

        lines = [f"Found {len(tickets)} support ticket(s) for {customer}:"]
        for t in tickets:
            lines.append(
                f"- Ticket ID: {t['ticket_id']} | Status: {t['status']} | Priority: {t.get('priority') or 'Normal'} | "
                f"Issue: {t['issue']} | Resolution: {t.get('resolution') or 'Pending'}"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing tickets: {str(e)}"


@tool
def update_ticket_status_tool(ticket_id: str, status: Optional[str] = None, priority: Optional[str] = None, resolution: Optional[str] = None) -> str:
    """Use this tool to update or escalate a support ticket's status, priority level, or resolution notes."""
    try:
        payload = {}
        if status:
            payload["status"] = status
        if priority:
            payload["priority"] = priority
        if resolution:
            payload["resolution"] = resolution

        r = api_request("PATCH", f"/tickets/{ticket_id}", json=payload)
        if r.status_code != 200:
            return f"Failed to update Ticket '{ticket_id}': {r.text}"
        data = r.json()
        return (
            f"Support ticket '{ticket_id}' updated successfully. "
            f"Status: {data['status']} | Priority: {data.get('priority') or 'Normal'} | "
            f"Assigned To: {data.get('assigned_to') or 'Unassigned'}."
        )
    except Exception as e:
        return f"Error updating ticket: {str(e)}"
