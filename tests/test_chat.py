from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from pydantic import Field

from tests.conftest import ADMIN_ID, OTHER_ID, OWNER_ID, confirm_order_preview, sign_in
from tests.test_agent import FakeToolCallingChatModel


class RecordingChatModel(FakeToolCallingChatModel):
    prompts: list[list[BaseMessage]] = Field(default_factory=list)
    tool_names: set[str] = Field(default_factory=set)

    def bind_tools(self, tools, **kwargs):
        self.tool_names = {tool.name for tool in tools}
        return self

    def _generate(self, messages, *args, **kwargs):
        self.prompts.append(list(messages))
        return super()._generate(messages, *args, **kwargs)


def test_chat_requires_bearer_and_valid_message(api_client):
    with patch("agent.agent.ChatGoogleGenerativeAI") as provider:
        assert api_client.post("/chat", json={"message": "Hello"}).status_code == 401
        assert api_client.post(
            "/chat", headers={"Authorization": "Bearer invalid"}, json={"message": "Hello"},
        ).status_code == 401
        headers = sign_in(api_client, OWNER_ID)
        for body in ({"message": " "}, {"message": "Hello", "session_id": "client-chosen"}):
            assert api_client.post("/chat", headers=headers, json=body).status_code == 422
        provider.assert_not_called()


def test_chat_history_is_scoped_to_each_login(api_client):
    original = sign_in(api_client, OWNER_ID)
    another_login = sign_in(api_client, OWNER_ID)
    other_customer = sign_in(api_client, OTHER_ID)
    models = []

    def new_model(**kwargs):
        model = RecordingChatModel(responses=[AIMessage(content="I can help.")])
        models.append(model)
        return model

    with patch("agent.agent.ChatGoogleGenerativeAI", side_effect=new_model):
        response = api_client.post("/chat", headers=original, json={"message": "Private first message"})
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json() == {"reply": "I can help.", "order_previews": []}
        assert api_client.post("/chat", headers=original, json={"message": "Follow up"}).status_code == 200
        assert api_client.post("/chat", headers=another_login, json={"message": "New login"}).status_code == 200
        assert api_client.post("/chat", headers=other_customer, json={"message": "Other user"}).status_code == 200
        assert api_client.post("/auth/logout", headers=original).status_code == 204
        assert api_client.post("/chat", headers=original, json={"message": "After logout"}).status_code == 401
        assert api_client.post("/chat", headers=another_login, json={"message": "Still signed in"}).status_code == 200

    assert len(models) == 3
    assert len(api_client.app.state.chat_sessions) == 2
    first_history = models[0].prompts[-1]
    assert [message.content for message in first_history if isinstance(message, HumanMessage)] == [
        "Private first message", "Follow up",
    ]
    assert any(isinstance(message, AIMessage) and message.content == "I can help." for message in first_history)
    assert [message.content for message in models[1].prompts[-1] if isinstance(message, HumanMessage)] == [
        "New login", "Still signed in",
    ]
    assert [message.content for message in models[2].prompts[-1] if isinstance(message, HumanMessage)] == ["Other user"]


@pytest.mark.parametrize(("user_id", "visible"), [(OWNER_ID, True), (OTHER_ID, False), (ADMIN_ID, True)])
def test_chat_tools_reuse_the_callers_permissions(api_client, user_id, visible):
    headers = sign_in(api_client, user_id)
    model = RecordingChatModel(responses=[
        AIMessage(content="", tool_calls=[{
            "name": "check_order_status", "args": {"order_id": "VN1024"}, "id": "lookup",
        }]),
        AIMessage(content="Order lookup complete."),
    ])
    with patch("agent.agent.ChatGoogleGenerativeAI", return_value=model):
        response = api_client.post("/chat", headers=headers, json={"message": "Find order VN1024"})

    assert response.status_code == 200
    observations = [message.content for message in model.prompts[-1] if isinstance(message, ToolMessage)]
    assert len(observations) == 1
    assert ("Status: In Transit" in observations[0]) is visible
    assert ("couldn't find" in observations[0]) is not visible
    assert ("update_ticket_status_tool" in model.tool_names) is (user_id == ADMIN_ID)


def test_chat_order_preview_requires_separate_confirmation(api_client):
    headers = sign_in(api_client, OWNER_ID)
    model = RecordingChatModel(responses=[
        AIMessage(content="", tool_calls=[{
            "name": "update_delivery_address_tool",
            "args": {"order_id": "VN1024", "new_address": "42 Chat Street"},
            "id": "address_preview",
        }]),
        AIMessage(content="Please confirm the address change."),
        AIMessage(content="Use the confirmation button to approve."),
    ])
    original = api_client.get("/orders/VN1024", headers=headers).json()

    with patch("agent.agent.ChatGoogleGenerativeAI", return_value=model):
        response = api_client.post("/chat", headers=headers, json={"message": "Change my address"})
        assert response.status_code == 200
        preview, = response.json()["order_previews"]
        assert preview["change"]["new_address"] == "42 Chat Street"
        follow_up = api_client.post("/chat", headers=headers, json={"message": "Yes"})
        assert follow_up.status_code == 200
        assert follow_up.json()["order_previews"] == []

    assert all(preview["confirmation_token"] not in str(prompt) for prompt in model.prompts)
    assert api_client.get("/orders/VN1024", headers=headers).json() == original
    confirmed = confirm_order_preview(api_client, headers, preview)
    assert confirmed.status_code == 200
    assert confirmed.json()["delivery_address"] == "42 Chat Street"


def test_chat_checkout_preserves_supplied_phone_in_preview_and_order(api_client):
    headers = sign_in(api_client, OWNER_ID)
    model = RecordingChatModel(responses=[
        AIMessage(content="What phone number should we use for delivery?"),
        AIMessage(content="", tool_calls=[{
            "name": "create_order_tool", "id": "checkout",
            "args": {"product_id": "PROD-002", "delivery_address": "42 Chat Street", "contact_phone": "+84 90 123 4567"},
        }]),
        AIMessage(content="Please review the order and confirm."),
    ])

    with patch("agent.agent.ChatGoogleGenerativeAI", return_value=model):
        initial = api_client.post("/chat", headers=headers, json={"message": "Buy the Logitech mouse for 42 Chat Street."})
        assert initial.status_code == 200
        assert initial.json()["order_previews"] == []
        completed = api_client.post("/chat", headers=headers, json={"message": "+84 90 123 4567"})
        assert completed.status_code == 200
        preview, = completed.json()["order_previews"]
        assert preview["change"]["contact_phone"] == "+84901234567"

    confirmed = confirm_order_preview(api_client, headers, preview)
    assert confirmed.status_code == 200
    assert confirmed.json()["contact_phone"] == "+84901234567"


def test_chat_returns_generic_error_when_provider_unavailable(api_client):
    headers = sign_in(api_client, OWNER_ID)
    with patch("agent.agent.ChatGoogleGenerativeAI", side_effect=RuntimeError("private provider configuration")):
        response = api_client.post("/chat", headers=headers, json={"message": "Hello"})

    assert response.status_code == 502
    assert response.json() == {"detail": "The assistant could not complete this message."}
