# 🤖 SmartOps Agent – AI Customer Support & Operations Assistant

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/Framework-LangChain-green.svg)](https://www.langchain.com/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![SQLModel](https://img.shields.io/badge/Database-SQLModel%20%2B%20SQLite-blueviolet.svg)](https://sqlmodel.tiangolo.com/)
[![ChromaDB](https://img.shields.io/badge/VectorStore-ChromaDB-orange.svg)](https://www.trychroma.com/)

---

## 📋 Overview

**SmartOps Agent** is an intelligent customer support and operations assistant built for **TechShop Vietnam**, a consumer electronics retailer. It leverages **Retrieval-Augmented Generation (RAG)** and **LangChain tool-calling agents** (powered by **Google Gemini 3.5 Flash**) to automate real customer inquiries — from checking order statuses, modifying delivery addresses, and verifying warranty policies to creating support tickets, dispatching confirmation emails, and looking up transaction details — all through natural conversation in both **Vietnamese** and **English**.

The agent selects from **15 specialized tools** based on the signed-in role and can chain steps in one turn, such as looking up an order, checking return policy, and creating a support ticket.

---

## ✨ Key Features

| Feature | Description |
|---|---|
| **📚 RAG Knowledge Base** | Grounded answer generation using ChromaDB vector search + `BAAI/bge-large-en-v1.5` embeddings with source citations |
| **📦 Order Management (6 Tools)** | Check status, list customer orders, cancel orders, update delivery address, request returns, and create new orders |
| **🛍️ Product & Inventory (2 Tools)** | Search product catalog and query detailed product specifications, stock levels, and warranty information |
| **🎫 Ticket Lifecycle (3 Tools)** | Create support tickets, list user tickets, and update ticket resolution status |
| **👤 Customer CRM (1 Tool)** | Fetch user summary profiles and order/ticket history |
| **📧 Notifications (1 Tool)** | Send personalized email confirmation notices to customers |
| **💳 Financial Verification (1 Tool)** | Look up transaction status, payment methods, amounts, and banking references |
| **🧠 Multi-Turn Memory** | Maintains full conversation history and state retention using LangChain `ConversationBufferMemory` |
| **🌐 Bilingual Support** | Seamlessly handles inquiries in both Vietnamese and English |
| **🔗 Autonomous Chaining** | Multi-step reasoning capability to invoke multiple tools in a single logical workflow |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      User Interface                             │
│                         (CLI)                                   │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                    SmartOps Agent Core                           │
│            LangChain AgentExecutor + Gemini 3.5 Flash           │
│               (with ConversationBufferMemory)                   │
├────────┬────────┬────────┬────────┬────────┬────────┬───────────┤
│  RAG   │ Order  │ Product│ Ticket │  User  │ Email  │Txn Status │
│ Tool   │ Tools  │ Tools  │ Tools  │ Tool   │ Tool   │   Tool    │
│ (1)    │ (6)    │ (2)    │ (3)    │ (1)    │ (1)    │   (1)     │
└───┬────┴───┬────┴───┬────┴───┬────┴───┬────┴───┬────┴────┬──────┘
    │        │        │        │        │        │         │
    ▼        └────────┴────────┴────────┴────────┴─────────┘
┌──────────┐                            │
│ ChromaDB │                            ▼
│ Vector   │              ┌────────────────────────────┐
│ Store    │              │   FastAPI REST Backend     │
│ (BGE-    │              │ ┌────────────────────────┐ │
│ Large)   │              │ │ SQLModel (SQLAlchemy)  │ │
│          │              │ │   + SQLite Database    │ │
└──────────┘              │ └────────────────────────┘ │
                          └────────────────────────────┘
```

---

## 📁 Project Structure

```
smartops-agent/
│
├── agent/                          # AI Agent Core
│   ├── agent.py                    # SmartOpsAgent class — LangChain AgentExecutor & Gemini LLM setup
│   ├── prompt.py                   # System prompt & tool selection instructions
│   └── tools/                      # 15 LangChain Tool definitions
│       ├── rag_tool.py             # Policy & FAQ search via RAG QA chain
│       ├── order_tool.py           # Order status, list, cancel, update address, return, create
│       ├── product_tool.py         # Search products & get detailed specs
│       ├── ticket_tool.py          # Create ticket, list tickets, update ticket status
│       ├── user_tool.py            # User summary profile lookup
│       ├── email_tool.py           # Email notification dispatcher
│       └── transaction_tool.py     # Payment/transaction status lookup
│
├── rag/                            # RAG Pipeline Components
│   ├── retriever.py                # ChromaRetriever — similarity search using BGE-Large embeddings
│   └── qa_chain.py                 # QAChainBuilder — retrieval chain with Gemini LLM & source citation
│
├── ingestion/                      # Data Ingestion Pipeline
│   ├── loader.py                   # Load Markdown files via LangChain TextLoader
│   ├── chunker.py                  # Split by Markdown headers + recursive character splitting
│   └── vectorstore.py              # Embed & persist document chunks into ChromaDB
│
├── mock_api/                       # FastAPI REST Server & Database
│   ├── main.py                     # FastAPI entry point with CORS & router wiring
│   ├── database.py                 # SQLModel SQLite database engine & session dependency
│   ├── models.py                   # SQLModel relational table definitions (Users, Products, Orders, Tickets, Txns)
│   ├── seed.py                     # Initial seed data generator
│   └── routers/
│       ├── orders.py               # Order endpoints (GET, POST, PATCH, cancel, return)
│       ├── products.py             # Product lookup endpoints (search, details)
│       ├── tickets.py              # Support ticket endpoints (POST, GET by user, PATCH)
│       ├── users.py                # Customer profile & summary endpoints
│       ├── transactions.py         # Transaction lookup endpoints
│       └── emails.py               # Email dispatch notification endpoint
│
├── data/                           # RAG Source Knowledge Base
│   ├── techshop_faq.md             # Store FAQ document
│   ├── techshop_refund_policy.md   # Return, refund, and shipping policies
│   ├── techshop_sample_data.md     # Reference catalog data
│   └── customer_support_chat_log.md# Historical support conversations
│
├── tests/                          # Automated test suite
│   ├── test_agent.py               # End-to-end agent tool chaining tests
│   ├── test_tools.py               # Unit tests for all 15 tools
│   ├── test_ecom_routers.py        # REST API endpoint unit tests
│   ├── test_mock_api_integration.py# Integration tests against live backend
│   └── test_retriever.py           # RAG retrieval accuracy & MRR evaluation
│
├── notebooks/                      # RAG exploration & agent debugging notebooks
├── .env                            # Environment variables (API keys & configuration)
└── requirements.txt                # Project dependencies
```

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| **LLM Engine** | Google Gemini 3.5 Flash Lite | Agent reasoning, tool decision-making & response generation |
| **Agent Framework** | LangChain (`create_tool_calling_agent`) | Tool binding, system prompt management, memory handling |
| **Dense Embeddings** | HuggingFace `BAAI/bge-large-en-v1.5` | 1024-dimensional semantic document embeddings |
| **Vector Store** | ChromaDB | Local persistent vector store for similarity search |
| **Backend REST API** | FastAPI + Uvicorn | Async REST microservice backend |
| **Database & ORM** | SQLModel (SQLAlchemy + Pydantic v2) | Relational ORM models with SQLite persistent database (`smartops.db`) |
| **HTTP Client** | `httpx` | Asynchronous HTTP client for tool API invocations |
| **Testing** | `pytest` | Unit, integration, authorization, and retrieval evaluation tests |
| **Runtime** | Python 3.10+ | Core runtime environment |

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+** installed
- A **Google Gemini API Key** ([Get your key here](https://aistudio.google.com/))

### 1. Clone the Repository

```bash
git clone https://github.com/Nguyenvanlen2412/smartOps-Agent.git
cd smartOps-Agent
```

### 2. Create and Activate Virtual Environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the root directory:

```env
# Google Gemini API Key
GOOGLE_API_KEY=your-google-api-key-here

# FastAPI Backend URL
API_BASE_URL=http://127.0.0.1:8000
```

Generate a signing key with `python -c "import secrets; print(secrets.token_urlsafe(48))"` and add it to the same `.env` as `JWT_SECRET_KEY`. The API uses it to issue 30-minute bearer tokens.

### 5. Run Document Ingestion (ChromaDB)

Index the public FAQ and policy documents in ChromaDB:

```bash
python -m ingestion.vectorstore
```

### 6. Start the Backend API Server

Start the FastAPI backend (which automatically initializes and seeds the SQLite database `smartops.db` on first run):

```bash
uvicorn mock_api.main:app --reload
```

The API will be running at `http://127.0.0.1:8000`. Access the interactive Swagger documentation at `http://127.0.0.1:8000/docs`.

### 7. Run the SmartOps Agent CLI

For a new customer, sign up in the storefront or use `POST /auth/signup` in Swagger (`/docs`) with `name`, `email`, and a password of at least 12 characters. The storefront signs in with the registered email and password. Use the returned `user_id` for the CLI.

For existing seeded customers and staff, provision logins in a terminal on the backend machine. Both commands prompt for a password.

```bash
python -m mock_api.provision_account U00421
python -m mock_api.provision_account ADMIN001 --role admin --name "TechShop Admin" --email admin@example.test
```

Start the CLI in a separate terminal and enter the user ID and password when prompted.

```bash
python -m agent.agent
```

Type `logout` to end the current session and return to sign-in. `quit` or `exit` signs out and closes the CLI. Signing out clears the current conversation history.

For checkout, cancellation, address changes, and returns, the CLI displays the API preview and prompts `Apply this order change? [y/N]`. Enter `y` to apply the displayed change. Enter `n` or press Enter to decline.

### Manage accounts and sessions

Run these commands in a terminal on the backend machine. Password reset prompts for a new password and confirmation.

```bash
python -m mock_api.provision_account U00421 --reset-password
python -m mock_api.provision_account U00421 --disable
python -m mock_api.provision_account U00421 --enable
```

Resetting a password or disabling a login revokes every session for that account. Re-enabling an account allows a new sign-in. Existing SQLite databases are upgraded automatically on startup. Sign in again after upgrading from tokens issued before session tracking was added.

---

## TechShop storefront

Start the FastAPI backend as shown above. In another terminal, use Node.js 22.12 or newer to start the React and TypeScript storefront.

```bash
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite. The storefront calls FastAPI at `http://127.0.0.1:8000` through the `/api` proxy. Set `TECHSHOP_API_TARGET` in `frontend/.env.local` to point the local proxy elsewhere. The catalog (with price range, stock, and sort filters), accounts (`/ho-so`), support tickets (`/ho-tro`), checkout (with shipping method and payment selection), and self-service order management (`/don-hang`) use the existing API. The cart persists in browser `localStorage`. Cart and chat checkout collect a delivery address and contact phone number for each order.

Run `npm run build` from `frontend/` to type-check and build the storefront. For static hosting, route `/api` to FastAPI or set `VITE_API_BASE_URL` at build time, and configure the host to serve `index.html` for storefront routes.

To use the assistant, configure `GOOGLE_API_KEY` on the backend and index the FAQ and policy documents as shown above. Open **Trợ lý TechShop** in the storefront and sign in. The chat panel stays open as you browse, and closing it keeps the visible messages until you reload or sign out. Review order changes in the chat and select **Xác nhận** to apply them.

### Order approval and email receipts

New orders from chat and the cart appear as **Chờ xác nhận** in the customer's order history. Sign in with an admin account to see the pending-order count and select **Duyệt đơn** to move an order to **Đang xử lý**. The queue refreshes every 30 seconds. New orders start without shipping details until a shipment is arranged.

To send order receipt emails for new checkouts, configure an SMTP sender in the backend `.env` and restart FastAPI.

```dotenv
SMTP_HOST=smtp.example.com
SMTP_PORT=587
SMTP_FROM=orders@example.com
SMTP_USERNAME=your-smtp-user
SMTP_PASSWORD=your-smtp-password
```

The worker uses STARTTLS by default and implicit TLS on port 465. Leave both credential variables empty for a relay that accepts unauthenticated TLS connections. Once configured, checkout saves one receipt to the delivery queue in the same transaction as the order. Delivery runs in the background and retries failed attempts. The receipt acknowledges that TechShop received the order.

### Storefront artwork

The WebP assets in `frontend/public/media/` were made with the built-in image generator. The product images are illustrations.

- **Banner prompt**. Create a 3:2 Vietnamese electronics storefront hero with an open silver laptop displaying abstract electric-blue fabric, a graphite phone, and graphite headphones on low midnight-blue plinths. Group the devices toward the right, leave dark space at the left, and use cobalt rim lighting. Omit people, text, logos, and retail badges.
- **Product image prompt**. Create a 4-column by 2-row sheet of isolated photoreal product illustrations on pale cool gray. The first row contains a light-blue phone, a graphite mouse, an open silver laptop, and black headphones. The second row contains a black fitness band, a charcoal gaming laptop, a dark compact keyboard, and a lavender tablet. Leave padding around each product and omit props, labels, and dividers.

## 💬 Usage Examples

### 📦 Order Tracking & Management
```text
You: Đơn hàng VN1024 của tôi đang ở đâu?

Agent: Đơn hàng VN1024 của bạn hiện đang trong trạng thái "In Transit" (Đang vận chuyển).
       • Đơn vị vận chuyển: Giao Hang Nhanh (GHN)
       • Mã vận đơn: GHN-88291047
       • Dự kiến giao hàng: 2025-05-22
       • Địa chỉ nhận: 45 Hoang Quoc Viet, Cau Giay, Hanoi
```

### 📚 Policy Search (RAG with Citation)
```text
You: What is the refund policy for VNPay payments?

Agent: According to TechShop's policy, refunds for orders paid via VNPay QR are processed 
       back to your original VNPay account within 5-7 business days after the return item 
       passes inspection.
       [Source: techshop_refund_policy.md]
```

### 🎫 Customer Support Ticket
```text
You: Tai nghe trong đơn VN1027 của tôi bị hỏng một bên. Hãy hỗ trợ tôi.

Agent: Tôi đã kiểm tra đơn hàng VN1027 (Sony WH-1000XM5) và tạo yêu cầu hỗ trợ kỹ thuật TKT-8832 cho bạn.
```

---

## 🔌 API Endpoints Reference

Sign in with `POST /auth/login` using a JSON body with `email` and `password`. The CLI provides `user_id` in place of `email`. Send the returned `access_token` in the `Authorization: Bearer <token>` header. Customers access their own records. Admins can read customer records and handle staff-only ticket updates and simulated notifications. Order changes require ownership. The product catalog is public.

| Category | Method | Endpoint | Description |
|---|---|---|---|
| **Authentication** | `POST` | `/auth/signup` | Create a customer account and get its generated user ID |
| **Authentication** | `POST` | `/auth/login` | Sign in and get a bearer token |
| **Authentication** | `POST` | `/auth/change-password` | Change password for the signed-in user and revoke other sessions |
| **Authentication** | `POST` | `/auth/logout` | Revoke the session for the supplied bearer token |
| **Chat** | `POST` | `/chat` | Send a message to the signed-in assistant session |
| **Orders** | `GET` | `/orders/{order_id}` | Fetch order details by ID |
| | `GET` | `/orders/me` | List orders for the signed-in customer |
| | `GET` | `/orders/user/{user_id}` | List all orders for a specific user |
| | `POST` | `/orders` | Prepare a checkout preview |
| | `POST` | `/orders/{order_id}/cancel` | Prepare an order cancellation preview |
| | `PATCH` | `/orders/{order_id}/address` | Prepare a shipping address change preview |
| | `POST` | `/orders/{order_id}/return` | Prepare an order return preview |
| **Order actions** | `POST` | `/order-actions/preview` | Preview a `create`, `cancel`, `update_address`, or `return` action |
| | `POST` | `/order-actions/{action_id}/confirm` | Apply the previewed change and return the order |
| **Products** | `GET` | `/products` | Search, filter, sort, and page through the product catalog |
| | `GET` | `/products/categories` | List the available product categories |
| | `GET` | `/products/{product_id}` | Get product specs, price, and stock levels |
| **Tickets** | `POST` | `/tickets` | Create a support ticket |
| | `GET` | `/tickets/me` | List tickets for the signed-in customer |
| | `GET` | `/tickets/user/{user_id}` | List all support tickets for a user |
| | `GET` | `/tickets/{ticket_id}` | Fetch ticket details |
| | `PATCH` | `/tickets/{ticket_id}` | Admin update of ticket status, assignment, priority, or resolution |
| **Users** | `GET` | `/users/me`, `/users/me/summary` | Get the signed-in profile or summary |
| | `PATCH` | `/users/me` | Update signed-in customer name or email |
| | `GET` | `/users/{user_id}`, `/users/{user_id}/summary` | Get a customer profile or summary |
| **Transactions**| `GET` | `/transactions/me` | List financial transactions for the signed-in customer |
| | `GET` | `/transactions/{txn_id}` | Verify financial transaction status |
| **Emails** | `POST` | `/emails/notify` | Simulate an admin notification to a customer |

### Chat API

Set `GOOGLE_API_KEY` on the FastAPI backend and sign in with `POST /auth/login`. Send one message of up to 4,000 characters per request.

```http
POST /chat
Authorization: Bearer <access_token>
Content-Type: application/json

{"message":"Where is my order VN1024?"}
```

```json
{"reply":"Order VN1024 is in transit.","order_previews":[]}
```

The server calls Gemini and keeps the conversation in memory for the bearer session. Send follow-up messages using the same token. Each login starts with a fresh conversation. Logout clears its conversation and expired tokens return `401`. Run a single API worker for this version. A restart or reload clears its in-memory history.

If the assistant prepares an order change, `order_previews` contains the same preview objects as `POST /order-actions/preview`. Show each `change` to the customer. After explicit approval, call `POST /order-actions/{action_id}/confirm` with the preview's `confirmation_token` and the same bearer token. A chat message such as “yes” does not apply an order change.

### Catalog filters

```http
GET /products?category=Laptops&max_price=20000000&in_stock=true&sort=price_asc&limit=20&offset=0
```

Combine `query`, `category`, inclusive `min_price` and `max_price` in VND, and `in_stock` to narrow the results. `in_stock=true` matches available items and `in_stock=false` matches out-of-stock items. Omit it to include both. Set `sort` to `price_asc` or `price_desc`. Products with equal prices are ordered by product ID.

Use `limit` from 1 to 100 and `offset` to page through results. The body is an array of products, and `X-Total-Count` gives the number of matches before pagination. Omitting both pagination parameters returns every match. `GET /products/categories` returns an alphabetically sorted array of category names.

### Confirming order changes

Send the requested change to `POST /order-actions/preview`. For example, a cancellation body is `{"action":"cancel","order_id":"VN1029","reason":"Changed my mind"}`. The existing order write URLs also prepare previews and return `202 Accepted`.

Display the returned `change` to the customer. On approval, use the same bearer session to call `POST /order-actions/{action_id}/confirm` with JSON containing the returned `confirmation_token`. Keep that token in the client. A preview expires after five minutes. Repeating a successful confirmation in the same session returns the original result without applying the change again. Ineligible or changed orders require a new preview.

### Checkout prices and stock

For checkout, send catalog product IDs and positive integer quantities. For example, `POST /orders` accepts the following body.

```json
{
  "items": [{"product_id": "PROD-002", "quantity": 2}],
  "payment": "VNPay QR",
  "delivery_address": "123 Test Street, Hanoi",
  "contact_phone": "+84 90 123 4567"
}
```

The contact phone number is required at checkout and accepts 8 to 15 digits, an optional leading `+`, and common formatting separators. The preview shows the contact number, catalog names, unit prices, and the total in VND. Confirmation rechecks the quote and availability, then saves the order and deducts stock together. A changed quote or stock shortage returns `409 Conflict`. Confirming cancellation restores stock for catalog-backed orders. Order details retain the name and unit price recorded at checkout.

---

## 🧪 Testing & Quality Assurance

The pytest suite covers tool behavior, API integration, authorization, retrieval quality, and agent behavior.

```bash
# Run all tests
python -m pytest tests/ -v
```

### Test Coverage Highlights

- **Retriever MRR & Quality (`test_retriever.py`)**: Tests Mean Reciprocal Rank (MRR) and semantic retrieval accuracy across 12 domain query scenarios (return windows, warranties, accepted payment methods).
- **Tool Unit Tests (`test_tools.py`)**: Validates execution logic, error handling, and parameter parsing for all 15 LangChain tools.
- **Router Integration (`test_ecom_routers.py` & `test_mock_api_integration.py`)**: Verifies FastAPI endpoint responses and SQLModel SQLite database queries.
- **End-to-End Agent Execution (`test_agent.py`)**: Tests multi-step tool chaining, tool wiring registration, and prompt compliance.

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).
