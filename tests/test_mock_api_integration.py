"""End-to-end contract tests: run the real mock_api FastAPI app in a background
thread and drive it through the actual tool implementations (real HTTP calls,
real Pydantic (de)serialization) instead of mocked httpx responses. This is what
catches drift between a tool's expectations and the backend's actual response
shape -- e.g. it caught agent/tools/transaction_tool.py reading fields
(customer, transaction_date, amount) that mock_api never returns.
"""

import socket
import threading
import time
from unittest.mock import Mock, patch

import httpx
import pytest
import uvicorn
from langchain_core.messages import AIMessage, ToolMessage

from agent.agent import run_cli
from agent.api_client import use_api_client
from mock_api.main import app
from agent.tools.order_tool import check_order_status_tool
from agent.tools.ticket_tool import create_ticket_tool
from agent.tools.email_tool import send_email_tool
from agent.tools.transaction_tool import check_transaction_status
from tests.conftest import ADMIN_ID, OTHER_ID, OWNER_ID, TEST_PASSWORD, sign_in
from tests.test_agent import FakeToolCallingChatModel


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def live_api_base_url(isolated_api_db, monkeypatch):
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "mock_api server failed to start within 10s"

    monkeypatch.setenv("API_BASE_URL", base_url)
    try:
        yield base_url
    finally:
        server.should_exit = True
        thread.join(timeout=5)


@pytest.fixture
def signed_in_tool_client(live_api_base_url, request):
    user_id = getattr(request, "param", OWNER_ID)
    with httpx.Client(base_url=live_api_base_url, timeout=5) as client:
        client.headers.update(sign_in(client, user_id))
        with use_api_client(client):
            yield client


class OrderLookupModel(FakeToolCallingChatModel):
    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        if isinstance(messages[-1], ToolMessage):
            result.generations[0].message.content = messages[-1].content
        return result


@pytest.mark.parametrize(
    ("user_id", "expected_output"),
    [(OWNER_ID, "Status: In Transit"), (OTHER_ID, "couldn't find any information for Order ID 'VN1024'")],
)
def test_cli_order_lookup(live_api_base_url, user_id, expected_output, capsys):
    model = OrderLookupModel(responses=[
        AIMessage(content="", tool_calls=[
            {"name": "check_order_status", "args": {"order_id": "VN1024"}, "id": "order_lookup"},
        ]),
        AIMessage(content=""),
    ])
    with (
        patch("builtins.input", side_effect=[user_id, "Where is order VN1024?", "quit"]),
        patch("agent.agent.getpass", return_value=TEST_PASSWORD),
        patch("agent.agent.ChatGoogleGenerativeAI", return_value=model),
    ):
        assert run_cli() == 0

    output = capsys.readouterr().out
    assert f"Signed in as {user_id} (user)." in output
    assert expected_output in output


def test_cli_logout_revokes_session_and_clears_conversation(live_api_base_url, capsys):
    agents = [Mock(), Mock()]
    sessions = []

    def build_agent(*, api_client, role):
        sessions.append({"Authorization": api_client.headers["Authorization"]})
        return agents[len(sessions) - 1]

    with (
        patch("builtins.input", side_effect=[OWNER_ID, "My order", "logout", OTHER_ID, "My tickets", "quit"]),
        patch("agent.agent.getpass", return_value=TEST_PASSWORD),
        patch("agent.agent.SmartOpsAgent", side_effect=build_agent),
    ):
        assert run_cli() == 0

    for agent, message in zip(agents, ("My order", "My tickets")):
        agent.invoke.assert_called_once_with(message)
        agent.reset_memory.assert_called_once_with()

    output = capsys.readouterr().out
    assert f"Signed in as {OWNER_ID}" in output and f"Signed in as {OTHER_ID}" in output
    assert output.count("Signed out.") == 2
    with httpx.Client(base_url=live_api_base_url, timeout=5) as client:
        for headers in sessions:
            assert client.get("/users/me", headers=headers).status_code == 401


@pytest.mark.parametrize(("approval", "expected_status"), [("n", "Processing"), ("y", "Cancelled")])
def test_cli_order_change_waits_for_explicit_confirmation(live_api_base_url, capsys, approval, expected_status):
    model = OrderLookupModel(responses=[
        AIMessage(content="", tool_calls=[{
            "name": "cancel_order_tool", "args": {"order_id": "VN1029"}, "id": "cancel_preview",
        }]),
        AIMessage(content=""),
    ])

    with httpx.Client(base_url=live_api_base_url, timeout=5) as client:
        headers = sign_in(client, "U01245")
        inputs = iter(["U01245", "Cancel VN1029", approval, "quit"])

        def read_input(prompt):
            if prompt.startswith("Apply this order change?"):
                assert client.get("/orders/VN1029", headers=headers).json()["status"] == "Processing"
            return next(inputs)

        with (
            patch("builtins.input", side_effect=read_input),
            patch("agent.agent.getpass", return_value=TEST_PASSWORD),
            patch("agent.agent.ChatGoogleGenerativeAI", return_value=model),
        ):
            assert run_cli() == 0

        assert client.get("/orders/VN1029", headers=headers).json()["status"] == expected_status

    output = capsys.readouterr().out
    assert "Order change preview" in output
    assert "confirmation_token" not in output
    expected_message = "Order change applied for VN1029" if approval == "y" else "Order change declined."
    assert expected_message in output


class TestOrderToolAgainstLiveApi:

    def test_known_order(self, signed_in_tool_client):
        result = check_order_status_tool.invoke({"order_id": "VN1024"})
        assert "Nguyen Van An" in result
        assert "Status: In Transit" in result

    def test_unknown_order(self, signed_in_tool_client):
        result = check_order_status_tool.invoke({"order_id": "VN0000"})
        assert "couldn't find any information for Order ID 'VN0000'" in result


class TestTicketToolAgainstLiveApi:

    def test_create_ticket(self, signed_in_tool_client):
        result = create_ticket_tool.invoke({"issue": "Item arrived damaged"})
        assert result.startswith("Support ticket TKT-")
        assert result.endswith("for user U00421.")


@pytest.mark.parametrize("signed_in_tool_client", [ADMIN_ID], indirect=True)
class TestEmailToolAgainstLiveApi:

    def test_known_user(self, signed_in_tool_client):
        result = send_email_tool.invoke({"payload": "user_id=U00421; subject=Ticket update; content=We are on it."})
        assert "Email sent to Nguyen Van An (van.an@gmail.com)" in result

    def test_unknown_user(self, signed_in_tool_client):
        result = send_email_tool.invoke({"payload": "user_id=U99999; subject=Hi; content=Test"})
        assert result == "Could not send email: user not found."


class TestTransactionToolAgainstLiveApi:

    def test_known_transaction(self, signed_in_tool_client):
        result = check_transaction_status("TXN-20250518-00421")
        assert "User ID: U00421" in result
        assert "Status: Success" in result
        assert "Payment Method: VNPay QR" in result
        assert "Amount (VND): 9490000" in result
        assert "Linked Order: VN1024" in result

    def test_unknown_transaction(self, signed_in_tool_client):
        result = check_transaction_status("TXN-DOES-NOT-EXIST")
        assert "couldn't find any information for Transaction ID 'TXN-DOES-NOT-EXIST'" in result
