import os
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException

from .accounts import router as accounts
from .common import transaction
from .db import database_path, engine_for
from .photos import router as photos
from .workspaces import router as workspaces


def create_app(path: Path | None = None, key: bytes | None = None):
    key = key or os.environ.get("SCOPE_SECRET", "").encode()
    if len(key) < 32:
        raise RuntimeError("Set SCOPE_SECRET to a persistent secret of at least 32 random bytes")
    engine = engine_for(path or database_path())

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="Scope", version="0.3.0", lifespan=lifespan)
    app.state.engine = engine
    app.state.key = key

    @app.middleware("http")
    async def protect(request: Request, call_next):
        request.state.request_id = uuid4().hex
        size = request.headers.get("Content-Length", "0")
        if not size.isdecimal() or len(size) > 8 or int(size) > 1500000:
            response = JSONResponse(
                {"code": "body_too_large", "request_id": request.state.request_id}, status_code=413
            )
        elif any(
            part.isascii() and part.isdecimal() and (len(part) > 19 or int(part) > 2**63 - 1)
            for part in request.url.path.split("/")
        ):
            response = JSONResponse(
                {"code": "not_found", "request_id": request.state.request_id}, status_code=404
            )
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    @app.exception_handler(RequestValidationError)
    @app.exception_handler(IntegrityError)
    @app.exception_handler(OperationalError)
    async def error(request, exc):
        details = {}
        if isinstance(exc, RequestValidationError):
            status, code = 422, "invalid_input"
            details["fields"] = [
                str(e["loc"][-1])
                for e in exc.errors()
                if e["loc"] and e["type"] != "extra_forbidden"
            ]
        elif isinstance(exc, IntegrityError):
            status, code = 409, "conflict"
        elif isinstance(exc, OperationalError):
            status, code = 503, "storage_unavailable"
        else:
            status, code = exc.status_code, exc.detail
        return JSONResponse(
            {"code": code, "request_id": request.state.request_id, **details},
            status_code=status,
        )

    @app.get("/api/v1/health")
    def health():
        with transaction(engine, False) as db:
            return {
                "status": "ok",
                "revision": db.one("SELECT version_num FROM alembic_version").version_num,
            }

    app.include_router(accounts, prefix="/api/v1")
    app.include_router(photos, prefix="/api/v1")
    app.include_router(workspaces, prefix="/api/v1")
    return app
