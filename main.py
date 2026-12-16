"""E-Commerce Revenue ERP - FastAPI backend application (Full ERP)."""

import os
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from .database import engine, SessionLocal, Base
from . import models
from .seed_loader import init_db
from .auth import get_current_user, oauth2_scheme

# Routers
from .routers import system
from .routers import auth as auth_router
from .routers import users
from .routers import products
from .routers import categories
from .routers import suppliers
from .routers import purchasing
from .routers import erp_orders as orders_router
from .routers import payments_refunds
from .routers import expenses
from .routers import dashboard
from .routers import audit_notifications
from .routers import customers
from .routers import invoices

load_dotenv()

# Create all tables (idempotent) at import time.
# This includes both the Snowflake dimensional tables and the ERP operational tables.
models.Base.metadata.create_all(bind=engine)

# Seed sample data (users, roles, permissions, development data)
init_db()

app = FastAPI(
    title="E-Commerce Revenue ERP API",
    description=(
        "Complete ERP backend for the E-Commerce Revenue System. "
        "Implements JWT authentication, RBAC, Snowflake Schema analytics, "
        "and full business modules: orders, inventory, purchasing, finance, and more."
    ),
    version="2.0.0",
)

# CORS configuration (environment-driven).
_cors_origins = os.getenv("CORS_ORIGINS", "*")
origins = [o.strip() for o in _cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global exception handler for clean error responses
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

# Include all routers.
app.include_router(system.router)
app.include_router(auth_router.router)
app.include_router(users.router)
app.include_router(products.router)
app.include_router(categories.router)
app.include_router(suppliers.router)
app.include_router(purchasing.router)
app.include_router(orders_router.router)
app.include_router(payments_refunds.router)
app.include_router(expenses.router)
app.include_router(dashboard.router)
app.include_router(audit_notifications.router)
app.include_router(customers.router)
app.include_router(invoices.router)
app.include_router(system.alias_router)  # bare /health alias -> same handler as /api/health


# ---------------------------------------------------------------------------
# Serve the ERP frontend from this same app.
# Opening http://127.0.0.1:8000/ shows the actual ERP website (login page),
# and the API lives on the same origin under /api. Swagger stays at /docs.
# This mount MUST be last so all /api routes take precedence.
# ---------------------------------------------------------------------------
_FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if _FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(_FRONTEND_DIR), html=True), name="frontend")
