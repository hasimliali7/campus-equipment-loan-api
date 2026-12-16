"""Application entry point: builds the FastAPI app and wires everything together."""
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import init_db
from app.middleware import request_logging_middleware
from app.routers import loans

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Runs once at startup (before yield) and once at shutdown (after yield)."""
    init_db()
    yield


app = FastAPI(
    title="Campus Equipment Loan API",
    description="Tracks who borrowed which campus equipment, when it is due, and its status.",
    version="1.0.0",
    lifespan=lifespan,
)

app.middleware("http")(request_logging_middleware)
app.include_router(loans.router)


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    """Public liveness check (no token needed)."""
    return {"status": "ok"}
