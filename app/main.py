"""
FastAPI application entry point.

Assembles the app, includes routers, and configures logging.
Run with:  uvicorn app.main:app --reload
"""

import logging

from fastapi import FastAPI

from app.api.routes import router as agent_router
from app.config import LOG_LEVEL

# ─── Logging ────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s │ %(name)-30s │ %(levelname)-8s │ %(message)s",
    datefmt="%H:%M:%S",
)

# ─── App ────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Procurement Approval Agent",
    description=(
        "A lightweight enterprise procurement approval agent with an explicit"
        "Agent Harness, Tool Registry, Approval Boundary, and Schema Validation."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.include_router(agent_router)


@app.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "service": "procurement-agent"}
