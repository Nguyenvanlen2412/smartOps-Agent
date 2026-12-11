# mock_api/main.py
from contextlib import asynccontextmanager
from anyio import CapacityLimiter
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlmodel import Session

from mock_api.database import init_db, engine
from mock_api.seed import seed_initial_data
from mock_api.routers import auth_router, chat, emails, tickets, orders, transactions, products, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables and seed initial data on startup
    init_db()
    with Session(engine) as session:
        seed_initial_data(session)
    app.state.chat_sessions = {}
    app.state.chat_workers = CapacityLimiter(8)
    yield
    app.state.chat_sessions.clear()


app = FastAPI(
    title="TechShop Backend API",
    description="Backend data system & tool API for SmartOps AI Agent with SQLite database persistence.",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS to ensure local agents or web frontends can call endpoints smoothly
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)

# Register routers
app.include_router(auth_router.router)
app.include_router(chat.router)
app.include_router(orders.router)
app.include_router(orders.actions_router)
app.include_router(tickets.router)
app.include_router(transactions.router)
app.include_router(emails.router)
app.include_router(products.router)
app.include_router(users.router)


@app.get("/", tags=["Root"])
def root():
    return {
        "message": "Welcome to the TechShop Backend API",
        "docs": "Navigate to /docs to view the interactive Swagger API documentation."
    }
