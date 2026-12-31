import json
from datetime import date, datetime
from functools import wraps
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import Header
from fastapi.encoders import jsonable_encoder
from pydantic import StringConstraints

from ..common import check, digest, now
from ..domain.amounts import bounded
from ..workspaces import Permission, membership, money, require_permission

Key = Annotated[UUID, Header(alias="Idempotency-Key")]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Day = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d\d-\d\d$")]


def today(actor):
    return datetime.fromtimestamp(now(), ZoneInfo(actor.timezone)).date().isoformat()


def valid_day(value):
    try:
        date.fromisoformat(value)
    except ValueError:
        check(False, 422, "invalid_date")
    return value


def actual(actor, day):
    check(valid_day(day) <= today(actor), 422, "future_date")
    return day


def one(db, sql, *args):
    row = db.one(sql, *args)
    check(row, 404, "not_found")
    return row


def writable(db, w):
    actor = membership(db, w)
    check(actor.role != "viewer")
    return actor


def write(permission=None, *, both=False, party=False):
    """Validate current access even on replay. signed_in commits the effect and receipt together."""

    def decorate(func):
        @wraps(func)
        def execute(**kw):
            db, data, key = kw["db"], kw["data"], str(kw["key"])
            w = data.source if both else kw["w"]
            actor = (
                membership(db, w)
                if party
                else require_permission(db, w, permission)
                if permission
                else writable(db, w)
            )
            if both:
                require_permission(db, data.destination, Permission.CREATE)
            payload = {k: v for k, v in kw.items() if k not in ("db", "key")}
            signature = digest(
                json.dumps(jsonable_encoder(payload, exclude_unset=True), sort_keys=True)
            )
            ref = (db.uid, func.__name__, key)
            old = db.one(
                "SELECT fingerprint,result FROM receipts WHERE actor=? AND operation=? AND request_key=?",
                *ref,
            )
            if old:
                check(old.fingerprint == signature, 409, "key_conflict")
                return json.loads(old.result)
            db.actor = actor
            result = jsonable_encoder(func(**kw))
            db.run(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?,?)",
                db.uid,
                w,
                func.__name__,
                key,
                signature,
                json.dumps(result),
                now(),
            )
            return result

        return execute

    return decorate


def notify(db, w, m, event, related, tag):
    db.run(
        """INSERT OR IGNORE INTO notifications(workspace_id,recipient,type,related_id,created_at,dedup)
    SELECT ?,?,?,?,?,? FROM memberships m JOIN users u ON u.id=m.user_id WHERE m.id=? AND m.workspace_id=? AND m.status='active' AND u.deleted_at IS NULL""",
        w,
        m,
        event,
        related,
        now(),
        f"{event}:{related}:{m}:{tag}",
        m,
        w,
    )


def balances(db, w):
    rows = db.rows(
        """SELECT t.*,COALESCE((SELECT SUM(delta_minor) FROM goal_contributions g
    WHERE g.membership_id=t.membership_id),0) reserved FROM member_totals t WHERE workspace_id=? ORDER BY membership_id""",
        w,
    )
    base = one(db, "SELECT amount_minor FROM opening_balances WHERE workspace_id=?", w).amount_minor
    cash = bounded(
        base
        + sum(
            db.run(
                "SELECT cash_minor FROM transactions WHERE workspace_id=? AND status='active'", w
            ).scalars()
        )
    )
    check(sum(r.balance for r in rows) == cash, 409, "ledger_mismatch")
    members = []
    for r in rows:
        available = bounded(bounded(r.balance) - r.reserved)
        members.append(
            dict(
                membership_id=r.membership_id,
                balance=money(r.balance),
                allocated=money(r.reserved),
                unallocated=money(available),
                shortfall=money(max(-available, 0)),
            )
        )
    reserved = sum(r.reserved for r in rows)
    return dict(
        balance=money(cash),
        allocated=money(reserved),
        unallocated=money(cash - reserved),
        members=members,
        shortfalls=[m for m in members if m["shortfall"] != "0.00"],
    )
