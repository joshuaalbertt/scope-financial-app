"""Transactions, credentials and safe API errors."""

import hashlib
import hmac
import secrets
import time
from contextlib import contextmanager
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Path, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict

hasher = PasswordHasher()
_dummy = hasher.hash(secrets.token_urlsafe())
bearer = HTTPBearer(auto_error=False)


RecordId = Annotated[int, Path(gt=0, le=2**63 - 1)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


def check(test, status=403, code="forbidden"):
    if not test:
        raise HTTPException(status, code)


def now():
    return int(time.time())


def token():
    return secrets.token_urlsafe(32)


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def keyed(request, value):
    return hmac.digest(request.app.state.key, value.encode(), "sha256").hex()


def verify(stored, raw):
    try:
        hasher.verify(stored or _dummy, raw)
        return bool(stored)
    except VerifyMismatchError:
        return False


class Store:
    def __init__(self, conn):
        self.conn = conn

    def run(self, sql, *args):
        return self.conn.exec_driver_sql(sql, args)

    def one(self, sql, *args):
        return self.run(sql, *args).mappings().first()

    def rows(self, sql, *args):
        return self.run(sql, *args).mappings().all()

    def audit(self, action, workspace=None, target=None):
        self.run(
            "INSERT INTO audit_events(actor,action,workspace_id,target,created_at) VALUES(?,?,?,?,?)",
            self.uid,
            action,
            workspace,
            target,
            now(),
        )


@contextmanager
def transaction(engine, write=True):
    with engine.connect().execution_options(write=write) as conn, conn.begin():
        yield Store(conn)


def throttle(request, action, identity, limit=6):
    # Attempts must survive rollback of a denied operation and process restarts.
    host = request.client.host if request.client else "unknown"
    t = now()
    with transaction(request.app.state.engine) as db:
        db.run("DELETE FROM attempts WHERE expires_at<=?", t)
        for subject, maximum in [
            ("host:" + host, limit * 5),
            ("id:" + identity, limit),
        ]:
            key = keyed(request, action + ":" + subject)
            row = db.one("SELECT count FROM attempts WHERE bucket=?", key)
            check(not row or row["count"] < maximum, 429, "too_many_attempts")
            db.run(
                """INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(bucket)
                      DO UPDATE SET count=count+1""",
                key,
                t + 600,
            )


def signed_in(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    check(credentials, 401, "authentication_required")
    if request.url.path in {
        "/api/v1/auth/password",
        "/api/v1/auth/recovery-code/rotate",
        "/api/v1/me/delete",
        "/api/v1/workspace-invitations/redeem",
    }:
        with transaction(request.app.state.engine, False) as auth_db:
            subject = auth_db.one(
                "SELECT user_id FROM sessions WHERE digest=? AND revoked_at IS NULL AND expires_at>?",
                digest(credentials.credentials),
                now(),
            )
        check(subject, 401, "invalid_session")
        throttle(request, request.url.path, str(subject.user_id))
    with transaction(request.app.state.engine) as db:
        row = db.one(
            """SELECT s.id sid,u.* FROM sessions s JOIN users u ON s.user_id=u.id
            WHERE s.digest=? AND s.revoked_at IS NULL AND s.expires_at>? AND u.deleted_at IS NULL""",
            digest(credentials.credentials),
            now(),
        )
        check(row, 401, "invalid_session")
        db.uid = row.id
        db.user = row
        db.run("UPDATE sessions SET last_seen_at=? WHERE id=?", now(), row.sid)
        yield db


DB = Annotated[Store, Depends(signed_in, scope="function")]
