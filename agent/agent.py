from getpass import getpass

import httpx
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_classic.agents import AgentExecutor, create_tool_calling_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_classic.memory import ConversationBufferMemory
from dotenv import load_dotenv

load_dotenv()

from agent.api_client import ToolAPIClient, api_base_url, use_api_client
from agent.order_confirmation import collect_order_previews, review_order_preview
from agent.prompt import SYSTEM_PROMPT
from agent.tools.rag_tool import rag_tool
from agent.tools.order_tool import (
    check_order_status_tool,
    list_user_orders_tool,
    cancel_order_tool,
    update_delivery_address_tool,
    request_order_return_tool,
    create_order_tool,
)
from agent.tools.product_tool import search_products_tool, get_product_details_tool
from agent.tools.user_tool import get_user_summary_tool
from agent.tools.ticket_tool import (
    create_ticket_tool,
    list_user_tickets_tool,
    update_ticket_status_tool,
)
from agent.tools.email_tool import send_email_tool
from agent.tools.transaction_tool import check_transaction_status_tool


class SmartOpsAgent:
    """Encapsulates the full agent lifecycle: LLM, tools, memory, and execution."""

    DEFAULT_MODEL = "gemini-3.5-flash-lite"
    DEFAULT_TEMPERATURE = 0.2

    def __init__(
        self, model: str = None, temperature: float = None,
        *, api_client: ToolAPIClient | None = None, role: str = "user", verbose: bool = True,
    ):
        self.model = model or self.DEFAULT_MODEL
        self.temperature = temperature or self.DEFAULT_TEMPERATURE
        self._api_client = api_client
        self.tools = [
            rag_tool,
            check_order_status_tool,
            list_user_orders_tool,
            cancel_order_tool,
            update_delivery_address_tool,
            request_order_return_tool,
            create_order_tool,
            search_products_tool,
            get_product_details_tool,
            get_user_summary_tool,
            create_ticket_tool,
            list_user_tickets_tool,
            check_transaction_status_tool,
        ]
        if role == "admin":
            self.tools.extend([update_ticket_status_tool, send_email_tool])
        self.memory = ConversationBufferMemory(
            memory_key="chat_history", return_messages=True, output_key="output"
        )
        self._llm = ChatGoogleGenerativeAI(model=self.model, temperature=self.temperature)
        self._executor = self._build_executor(verbose)

    def _build_executor(self, verbose: bool) -> AgentExecutor:
        prompt = ChatPromptTemplate.from_messages([
            ("system", SYSTEM_PROMPT),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        agent = create_tool_calling_agent(self._llm, self.tools, prompt)
        return AgentExecutor(
            agent=agent,
            tools=self.tools,
            memory=self.memory,
            verbose=verbose,
            return_intermediate_steps=True,
        )

    def invoke(self, user_input: str, *, api_client: ToolAPIClient | None = None) -> str:
        """Send a message to the agent and return the output string."""
        with use_api_client(api_client if api_client is not None else self._api_client):
            response = self._executor.invoke({"input": user_input})
        output = response.get("output", "")
        if isinstance(output, list):
            texts = []
            for item in output:
                if isinstance(item, dict) and "text" in item:
                    texts.append(item["text"])
                elif isinstance(item, str):
                    texts.append(item)
                else:
                    texts.append(str(item))
            return "\n".join(texts)
        return str(output)

    def reset_memory(self):
        """Clear conversation history."""
        self.memory.clear()


def _sign_out(client: httpx.Client) -> None:
    try:
        response = client.post("/auth/logout")
        revoked = response.status_code in {204, 401}
    except httpx.RequestError:
        revoked = False
    finally:
        client.headers.pop("Authorization", None)

    if revoked:
        print("Signed out.")
    else:
        print("Signed out locally. The SmartOps API could not confirm session revocation.")


def _chat_session(client: httpx.Client, session: dict) -> bool:
    """Run one chat session and return whether to prompt for a new sign-in."""
    client.headers["Authorization"] = f"Bearer {session['access_token']}"
    agent = None
    try:
        agent = SmartOpsAgent(api_client=client, role=session["role"])
        print(f"Signed in as {session['user_id']} ({session['role']}). Type logout to switch accounts.")
        while True:
            user_input = input("\nYou: ")
            command = user_input.strip().lower()
            if command in {"logout", "exit", "quit"}:
                return command == "logout"
            with collect_order_previews() as previews:
                answer = agent.invoke(user_input)
            if previews:
                for preview in previews:
                    outcome = review_order_preview(client, preview)
                    agent.memory.chat_memory.add_ai_message(outcome)
                    print(outcome)
            else:
                print(f"Agent: {answer}")
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    finally:
        if agent is not None:
            agent.reset_memory()
        _sign_out(client)


def run_cli() -> int:
    with httpx.Client(base_url=api_base_url(), timeout=5) as client:
        while True:
            try:
                user_id = input("SmartOps user ID: ").strip()
                password = getpass("Password: ")
                login = client.post("/auth/login", json={"user_id": user_id, "password": password})
            except (EOFError, KeyboardInterrupt):
                print("\nSign-in cancelled.")
                return 1
            except httpx.RequestError:
                print("Could not reach the SmartOps API.")
                return 1

            if login.status_code != 200:
                if login.status_code in (401, 422):
                    print("Sign-in failed. Check your user ID and password.")
                else:
                    print(f"The SmartOps API could not complete sign-in (HTTP {login.status_code}).")
                return 1

            if not _chat_session(client, login.json()):
                print("Exiting the agent. Goodbye!")
                return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
