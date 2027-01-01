"""Workspace access and accounting checks run inside the caller's write transaction."""

import secrets
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pycountry
from fastapi import APIRouter, Header, Request
from pydantic import Field, StrictBool, StringConstraints, field_validator

from . import responses as out
from .common import DB, Body, RecordId, check, digest, keyed, now

router = APIRouter()
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Money = Annotated[str, StringConstraints(max_length=20, pattern=r"^[0-9]{1,17}(\.[0-9]{1,2})?$")]


class Permission(StrEnum):
    CREATE = "transaction.create"
    EDIT = "transaction.edit_own"
    GOAL = "goals.manage"
    BUDGET = "budgets.manage"
    CATEGORY = "categories.manage"
    RECONCILE = "reconcile"
    REPORT = "reports.view"
    EXPORT = "data.export"


class Settings(Body):
    name: Name
    timezone: Name = "Asia/Jakarta"
    currency: Currency = "IDR"

    @field_validator("timezone")
    @classmethod
    def validate_zone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as e:
            raise ValueError("Invalid time zone") from e
        return value

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value):
        if not pycountry.currencies.get(alpha_3=value):
            raise ValueError("Invalid currency")
        return value


class Create(Settings):
    kind: Literal["private", "shared"]
    opening_balance: Money
    owner_share: Money | None = None


class Version(Body):
    version: int = Field(strict=True, gt=0, le=2**63 - 1)


class Update(Version):
    name: Name | None = None
    timezone: Name | None = None
    currency: Currency | None = None


class Confirm(Version):
    confirm: StrictBool


class Invitation(Body):
    role: Literal["editor", "viewer"]


class Redeem(Body):
    code: str = Field(pattern=r"^[0-9]{6}$")
    workspace_id: int | None = Field(default=None, gt=0, le=2**63 - 1)


class Grants(Version):
    permissions: set[Permission]


def minor(s):
    whole, _, fraction = s.partition(".")
    amount = int(whole) * 100 + int(fraction.ljust(2, "0"))
    check(amount <= 2**63 - 1, 422, "amount_out_of_range")
    return amount


def money(n):
    return f"{'-' if n < 0 else ''}{abs(n) // 100}.{abs(n) % 100:02d}"


def membership(db, w, owner=False):
    row = db.one(
        """SELECT m.id,m.role,w.version,w.kind,w.currency,w.name,w.timezone
        FROM memberships m JOIN workspaces w ON w.id=m.workspace_id
        WHERE m.workspace_id=? AND m.user_id=? AND m.status='active' AND w.closed_at IS NULL
        AND (w.kind='shared' OR m.role='owner')""",
        w,
        db.uid,
    )
    check(row, 404, "not_found")
    check(not owner or row.role == "owner")
    return row


def permissions(db, member):
    if member.role == "owner":
        return sorted(p.value for p in Permission)
    if member.role == "viewer":
        return []
    return list(
        db.run(
            "SELECT permission FROM membership_permissions WHERE membership_id=? ORDER BY permission",
            member.id,
        ).scalars()
    )


def require_permission(db, w, permission: Permission):
    member = membership(db, w)
    check(permission in permissions(db, member))
    return member


def bump(db, w, expected):
    check(
        db.run(
            "UPDATE workspaces SET version=version+1 WHERE id=? AND version=? AND closed_at IS NULL",
            w,
            expected,
        ).rowcount,
        409,
        "stale_workspace",
    )
    return expected + 1


def target(db, w, m):
    member = db.one(
        "SELECT * FROM memberships WHERE workspace_id=? AND id=? AND status='active'", w, m
    )
    check(member, 404, "not_found")
    return member


def settled(db, w, m=None):
    check(
        not db.one(
            "SELECT 1 FROM member_totals WHERE workspace_id=? AND (? IS NULL OR membership_id=?) AND balance!=0",
            w,
            m,
            m,
        ),
        409,
        "outstanding_balance",
    )
    check(
        not db.one(
            "SELECT 1 FROM open_debts WHERE workspace_id=? AND (? IS NULL OR creditor=? OR debtor=?)",
            w,
            m,
            m,
            m,
        ),
        409,
        "unresolved_debt_or_claim",
    )
    check(
        not db.one(
            """SELECT 1 FROM goal_contributions WHERE workspace_id=?
        AND (? IS NULL OR membership_id=?) GROUP BY goal_id,membership_id HAVING SUM(delta_minor)!=0""",
            w,
            m,
            m,
        ),
        409,
        "active_goal_allocations",
    )


def summary(db, w):
    member = membership(db, w)
    opening = db.one("SELECT * FROM opening_balances WHERE workspace_id=?", w)
    totals = db.rows("SELECT * FROM member_totals WHERE workspace_id=?", w)
    return dict(
        id=w,
        name=member.name,
        kind=member.kind,
        currency=member.currency,
        timezone=member.timezone,
        role=member.role,
        membership_id=member.id,
        version=member.version,
        permissions=permissions(db, member),
        opening_balance=money(opening.amount_minor),
        opening_date=opening.business_date,
        balance=money(sum(r.balance for r in totals)),
        my_balance=money(next(r.balance for r in totals if r.membership_id == member.id)),
    )


@router.get("/workspaces", response_model=list[out.Workspace])
def workspaces(db: DB):
    ids = (
        db.run(
            """SELECT w.id FROM workspaces w JOIN memberships m ON m.workspace_id=w.id
        WHERE m.user_id=? AND m.status='active' AND w.closed_at IS NULL ORDER BY w.id""",
            db.uid,
        )
        .scalars()
        .all()
    )
    return [summary(db, w) for w in ids]


@router.get("/workspaces/{w}", response_model=out.Workspace)
def detail(w: RecordId, db: DB):
    return summary(db, w)


@router.post("/workspaces", status_code=201, response_model=out.Workspace)
def create(data: Create, db: DB, request_key: Annotated[UUID, Header(alias="Idempotency-Key")]):
    fingerprint = digest(data.model_dump_json())
    previous = db.one(
        "SELECT * FROM idempotency_records WHERE actor=? AND operation='create' AND request_key=?",
        db.uid,
        str(request_key),
    )
    if previous:
        check(previous.digest == fingerprint, 409, "key_conflict")
        return summary(db, previous.resource_id)
    amount = minor(data.opening_balance)
    check(
        data.owner_share is None or minor(data.owner_share) == amount,
        422,
        "opening_shares_mismatch",
    )
    t = now()
    date = datetime.fromtimestamp(t, ZoneInfo(data.timezone)).date().isoformat()
    w = db.run(
        "INSERT INTO workspaces(name,kind,currency,timezone,created_at) VALUES(?,?,?,?,?)",
        data.name,
        data.kind,
        data.currency,
        data.timezone,
        t,
    ).lastrowid
    owner = db.run(
        "INSERT INTO memberships(workspace_id,user_id,role,joined_at) VALUES(?,?,'owner',?)",
        w,
        db.uid,
        t,
    ).lastrowid
    db.run("INSERT INTO opening_balances VALUES(?,?,?)", w, amount, date)
    db.run("INSERT INTO opening_shares VALUES(?,?,?)", w, owner, amount)
    db.run(
        "INSERT INTO idempotency_records VALUES(?,'create',?,?,?,?)",
        db.uid,
        str(request_key),
        fingerprint,
        w,
        t,
    )
    db.audit("workspace.created", w, owner)
    return summary(db, w)


@router.patch("/workspaces/{w}", response_model=out.Workspace)
def update(w: RecordId, data: Update, db: DB):
    actor = membership(db, w, True)
    check(data.currency is None or data.currency == actor.currency, 409, "currency_locked")
    zone = data.timezone or actor.timezone
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        check(False, 422, "invalid_timezone")
    bump(db, w, data.version)
    db.run("UPDATE workspaces SET name=?,timezone=? WHERE id=?", data.name or actor.name, zone, w)
    db.audit("workspace.settings", w)
    return summary(db, w)


@router.get("/workspaces/{w}/memberships", response_model=list[out.Member])
def members(w: RecordId, db: DB):
    actor = membership(db, w)
    rows = db.rows(
        """SELECT m.id,m.role,m.status,u.display_name,t.balance
        FROM memberships m JOIN member_totals t ON t.membership_id=m.id
        JOIN users u ON u.id=m.user_id WHERE m.workspace_id=? ORDER BY m.id""",
        w,
    )
    return [
        dict(
            id=r.id,
            display_name=r.display_name,
            role=r.role,
            status=r.status,
            balance=money(r.balance),
            permissions=permissions(db, r)
            if actor.role == "owner" and r.status == "active"
            else None,
        )
        for r in rows
    ]


@router.patch("/workspaces/{w}/memberships/{m}/permissions", response_model=out.Granted)
def grant(w: RecordId, m: RecordId, data: Grants, db: DB):
    membership(db, w, True)
    check(target(db, w, m).role == "editor", 409, "editor_required")
    version = bump(db, w, data.version)
    db.run("DELETE FROM membership_permissions WHERE membership_id=?", m)
    for permission in data.permissions:
        db.run("INSERT INTO membership_permissions VALUES(?,?)", m, permission.value)
    db.audit("membership.permissions", w, m)
    return {"version": version, "permissions": sorted(data.permissions)}


@router.post("/workspaces/{w}/invitations", status_code=201, response_model=out.NewInvitation)
def invite(w: RecordId, data: Invitation, request: Request, db: DB):
    actor = membership(db, w, True)
    check(actor.kind == "shared", 409, "private_workspace")
    t = now()
    db.run(
        "UPDATE workspace_invitations SET revoked_at=? WHERE expires_at<=? AND redeemed_at IS NULL AND revoked_at IS NULL",
        t,
        t,
    )
    for _ in range(20):
        code = f"{secrets.randbelow(1000000):06d}"
        tag = keyed(request, "join:" + code)
        if not db.one(
            "SELECT id FROM workspace_invitations WHERE digest=? AND redeemed_at IS NULL AND revoked_at IS NULL",
            tag,
        ):
            break
    else:
        check(False, 503, "retry_later")
    iid = db.run(
        """INSERT INTO workspace_invitations(workspace_id,issuer,digest,role,expires_at)
        VALUES(?,?,?,?,?)""",
        w,
        actor.id,
        tag,
        data.role,
        t + 600,
    ).lastrowid
    db.audit("invitation.created", w, iid)
    return {"id": iid, "code": code, "expires_at": t + 600, "workspace_id": w, "role": data.role}


@router.get("/workspaces/{w}/invitations", response_model=list[out.Invitation])
def invitations(w: RecordId, db: DB):
    membership(db, w, True)
    return db.rows(
        """SELECT id,role,expires_at FROM workspace_invitations WHERE workspace_id=?
        AND redeemed_at IS NULL AND revoked_at IS NULL AND expires_at>? ORDER BY id""",
        w,
        now(),
    )


@router.post("/workspaces/{w}/invitations/{iid}/revoke", response_model=out.Revoked)
def cancel_invite(w: RecordId, iid: RecordId, db: DB):
    membership(db, w, True)
    check(
        db.run(
            """UPDATE workspace_invitations SET revoked_at=? WHERE id=? AND workspace_id=?
        AND revoked_at IS NULL AND redeemed_at IS NULL""",
            now(),
            iid,
            w,
        ).rowcount,
        404,
        "not_found",
    )
    db.audit("invitation.revoked", w, iid)
    return {"revoked": True}


@router.post("/workspace-invitations/redeem", response_model=out.Workspace)
def redeem(data: Redeem, request: Request, db: DB):
    t = now()
    entry = db.one(
        """SELECT i.* FROM workspace_invitations i
        JOIN workspaces w ON i.workspace_id=w.id
        JOIN memberships m ON i.issuer=m.id AND m.workspace_id=w.id
        WHERE i.digest=? AND i.redeemed_at IS NULL AND i.revoked_at IS NULL AND i.expires_at>?
        AND w.kind='shared' AND w.closed_at IS NULL AND m.status='active' AND m.role='owner'""",
        keyed(request, "join:" + data.code),
        t,
    )
    check(entry and data.workspace_id in (None, entry.workspace_id), 400, "invalid_invitation")
    w = entry.workspace_id
    existing = db.one(
        "SELECT id,status FROM memberships WHERE workspace_id=? AND user_id=?", w, db.uid
    )
    check(not existing or existing.status != "active", 409, "already_joined")
    if existing:
        m = existing.id
        db.run("DELETE FROM membership_permissions WHERE membership_id=?", m)
        db.run(
            "UPDATE memberships SET role=?,status='active',joined_at=?,closed_at=NULL WHERE id=?",
            entry.role,
            t,
            m,
        )
    else:
        m = db.run(
            "INSERT INTO memberships(workspace_id,user_id,role,joined_at) VALUES(?,?,?,?)",
            w,
            db.uid,
            entry.role,
            t,
        ).lastrowid
    db.run("UPDATE workspace_invitations SET redeemed_at=? WHERE id=?", t, entry.id)
    db.run("UPDATE workspaces SET version=version+1 WHERE id=?", w)
    db.audit("membership.rejoined" if existing else "membership.joined", w, m)
    return summary(db, w)


def end_membership(db, w, m, data, emergency):
    actor = membership(db, w, emergency)
    check(data.confirm, 422, "confirmation_required")
    check(emergency or actor.id == m)
    check(target(db, w, m).role != "owner", 409, "transfer_or_close_first")
    if not emergency:
        settled(db, w, m)
    version = bump(db, w, data.version)
    status = "revoked" if emergency else "left"
    db.run("UPDATE memberships SET status=?,closed_at=? WHERE id=?", status, now(), m)
    db.run("DELETE FROM membership_permissions WHERE membership_id=?", m)
    db.audit("membership." + status, w, m)
    return {"status": status, "version": version}


@router.post("/workspaces/{w}/memberships/{m}/leave", response_model=out.Ended)
def leave(w: RecordId, m: RecordId, data: Confirm, db: DB):
    return end_membership(db, w, m, data, False)


@router.post("/workspaces/{w}/memberships/{m}/revoke", response_model=out.Ended)
def revoke(w: RecordId, m: RecordId, data: Confirm, db: DB):
    return end_membership(db, w, m, data, True)


@router.post("/workspaces/{w}/memberships/{m}/transfer-owner", response_model=out.OwnerChange)
def transfer_owner(w: RecordId, m: RecordId, data: Confirm, db: DB):
    actor = membership(db, w, True)
    check(data.confirm, 422, "confirmation_required")
    check(actor.kind == "shared" and actor.id != m, 409, "invalid_successor")
    target(db, w, m)
    version = bump(db, w, data.version)
    # Exchange administrative authority without changing either financial identity.
    db.run("UPDATE memberships SET role='viewer' WHERE id=?", actor.id)
    db.run("DELETE FROM membership_permissions WHERE membership_id IN (?,?)", actor.id, m)
    db.run("UPDATE memberships SET role='owner' WHERE id=?", m)
    invalidate_invites(db, w)
    db.audit("membership.owner_changed", w, m)
    return {"version": version, "owner_id": m}


def invalidate_invites(db, w):
    db.run(
        """UPDATE workspace_invitations SET revoked_at=? WHERE workspace_id=?
        AND redeemed_at IS NULL AND revoked_at IS NULL""",
        now(),
        w,
    )


@router.post("/workspaces/{w}/close", response_model=out.Closed)
def close(w: RecordId, data: Confirm, db: DB):
    actor = membership(db, w, True)
    check(data.confirm, 422, "confirmation_required")
    settled(db, w)
    opening = db.one("SELECT amount_minor FROM opening_balances WHERE workspace_id=?", w)
    check(
        opening
        and opening.amount_minor
        + sum(
            db.run(
                "SELECT cash_minor FROM transactions WHERE workspace_id=? AND status='active'", w
            ).scalars()
        )
        == 0,
        409,
        "outstanding_cash",
    )
    bump(db, w, data.version)
    invalidate_invites(db, w)
    db.run("UPDATE workspaces SET closed_at=?,closed_by=? WHERE id=?", now(), actor.id, w)
    db.audit("workspace.closed", w)
    return {"closed": True}
