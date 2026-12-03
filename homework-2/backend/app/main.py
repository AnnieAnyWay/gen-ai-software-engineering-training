"""FastAPI application factory.

Run locally:  uv run uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .repository import TicketRepository
from .routes import router
from .service import TicketService, format_validation_errors

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"


def configure_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def create_app(repo: TicketRepository | None = None) -> FastAPI:
    configure_logging()
    app = FastAPI(
        title="Intelligent Customer Support API",
        version=__version__,
        description="Support tickets with CSV/JSON/XML bulk import and rule-based auto-classification.",
    )
    app.state.service = TicketService(repo or TicketRepository())

    origins = [o.strip() for o in os.getenv("CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Same {"error", "details"} shape for body, query and path problems, with HTTP 400.
        details = []
        for err in exc.errors():
            loc = list(err["loc"])
            if loc and loc[0] in ("body", "query", "path", "header"):
                loc = loc[1:]
            # Drop list indexes for query params (?priority=x -> "priority", not "priority.0").
            if err["loc"][:1] == ("query",):
                loc = [p for p in loc if not isinstance(p, int)]
            loc = [str(p) for p in loc]
            details.append({"field": ".".join(loc) or "body",
                            "message": err["msg"].removeprefix("Value error, ")})
        return JSONResponse(status_code=400, content={"error": "Validation failed", "details": details})

    @app.exception_handler(StarletteHTTPException)
    async def _http_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": exc.detail},
                            headers=getattr(exc, "headers", None))

    app.include_router(router)
    return app


app = create_app()

__all__ = ["app", "create_app", "format_validation_errors"]
