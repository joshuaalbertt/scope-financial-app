import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException

from . import debts as debts_service
from . import responses as out
from .accounts import router as accounts
from .activity import router as activity
from .adjustments import router as adjustments
from .backup import BackupPlan
from .common import transaction
from .db import database_path, engine_for
from .debts import router as debts
from .exports import router as exports
from .ledger import router as ledger
from .photos import router as photos
from .planning import router as planning
from .preferences import router as preferences
from .reports import router as reports
from .transfers import router as transfers
from .workspaces import router as workspaces


def create_app(path: Path | None = None, key: bytes | None = None):
    key = key or os.environ.get("SCOPE_SECRET", "").encode()
    if len(key) < 32:
        raise RuntimeError("Set SCOPE_SECRET to a persistent secret of at least 32 random bytes")
    database = path or database_path()
    plan = BackupPlan.configured(database)
    engine = engine_for(database)

    @asynccontextmanager
    async def lifespan(app):
        stop = asyncio.Event()
        await asyncio.to_thread(debts_service.run_due, engine)
        tasks = [asyncio.create_task(debts_service.worker(engine, stop))]
        if plan:
            tasks.append(asyncio.create_task(plan.worker(stop)))
        try:
            yield
        finally:
            stop.set()
            try:
                await asyncio.gather(*tasks)
            finally:
                engine.dispose()

    app = FastAPI(
        title="Scope",
        version="0.4.0",
        lifespan=lifespan,
        responses={
            **{
                status: {"model": out.Error}
                for status in (400, 401, 403, 404, 409, 413, 422, 429, 500)
            },
            503: {
                "model": out.Error,
                "headers": {
                    "Retry-After": {
                        "schema": {"type": "integer", "minimum": 1},
                        "description": "Delay in seconds before retrying with the original key.",
                    }
                },
            },
        },
    )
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
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    @app.exception_handler(RequestValidationError)
    @app.exception_handler(ResponseValidationError)
    @app.exception_handler(PoolTimeout)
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
        elif isinstance(exc, ResponseValidationError):
            # Never echo or log a response that failed validation, including credentials.
            status, code = 500, "invalid_response"
        elif isinstance(exc, PoolTimeout):
            status, code = 503, "storage_unavailable"
        elif isinstance(exc, IntegrityError):
            status, code = 409, "conflict"
        elif isinstance(exc, OperationalError):
            if "integer overflow" in str(exc.orig).lower():
                status, code = 422, "amount_out_of_range"
            else:
                status, code = 503, "storage_unavailable"
        else:
            status, code = exc.status_code, exc.detail
        return JSONResponse(
            {"code": code, "request_id": request.state.request_id, **details},
            status_code=status,
            headers={"Retry-After": "1"} if status == 503 else None,
        )

    @app.get("/api/v1/health", response_model=out.Health)
    def health():
        with transaction(engine, False) as db:
            return {
                "status": "ok",
                "revision": db.one("SELECT version_num FROM alembic_version").version_num,
            }

    app.include_router(accounts, prefix="/api/v1")
    app.include_router(photos, prefix="/api/v1")
    app.include_router(workspaces, prefix="/api/v1")
    app.include_router(ledger, prefix="/api/v1")
    app.include_router(activity, prefix="/api/v1")
    app.include_router(transfers, prefix="/api/v1")
    app.include_router(debts, prefix="/api/v1")
    app.include_router(adjustments, prefix="/api/v1")
    app.include_router(planning, prefix="/api/v1")
    app.include_router(reports, prefix="/api/v1")
    app.include_router(preferences, prefix="/api/v1")
    app.include_router(exports, prefix="/api/v1")
    return app
