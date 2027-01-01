import json
from typing import Literal

from fastapi import APIRouter
from pydantic import Field

from . import responses as out
from .accounts import normalized
from .common import DB, Body, RecordId, check, now
from .domain.amounts import Id, Signed, Split, bounded, positive, signed
from .services.finance import (
    Day,
    Key,
    Reason,
    actual,
    balances,
    notify,
    one,
    today,
    write,
)
from .services.ledger import (
    ORDINARY,
    PRIVATE,
    category_for,
    obligations,
    post,
    record,
    scoped_members,
    snapshot,
    tx,
)
from .workspaces import (
    Currency,
    Money,
    Name,
    Version,
    membership,
    money,
    require_permission,
)
from .workspaces import Permission as P

router = APIRouter(prefix="/workspaces/{w}")


class Category(Body):
    name: Name
    direction: Literal["income", "expense"]


class Rename(Version):
    name: Name


class Confirm(Version):
    confirm: Literal[True]


@router.get("/categories", response_model=list[out.CategoryInfo])
def categories(w: RecordId, db: DB, include_archived: bool = False):
    membership(db, w)
    return db.rows(
        "SELECT id,name,direction,version,archived_at FROM categories WHERE workspace_id=? AND (archived_at IS NULL OR ?) ORDER BY id",
        w,
        include_archived,
    )


@router.post("/categories", status_code=201, response_model=out.Category)
@write(P.CATEGORY)
def new_category(w: RecordId, data: Category, db: DB, key: Key):
    c = db.run(
        "INSERT INTO categories(workspace_id,name,direction,normalized) VALUES(?,?,?,?)",
        w,
        data.name,
        data.direction,
        normalized(data.name),
    ).lastrowid
    db.audit("category.created", w, c)
    return dict(id=c, version=1, **data.model_dump())


def active_category(db, w, c, v):
    row = one(
        db, "SELECT * FROM categories WHERE workspace_id=? AND id=? AND archived_at IS NULL", w, c
    )
    check(row.version == v, 409, "stale_category")


@router.patch("/categories/{c}", response_model=out.Renamed)
@write(P.CATEGORY)
def rename(w: RecordId, c: RecordId, data: Rename, db: DB, key: Key):
    active_category(db, w, c, data.version)
    db.run(
        "UPDATE categories SET name=?,normalized=?,version=version+1 WHERE id=?",
        data.name,
        normalized(data.name),
        c,
    )
    db.audit("category.renamed", w, c)
    return dict(id=c, name=data.name, version=data.version + 1)


@router.post("/categories/{c}/archive", response_model=out.Archived)
@write(P.CATEGORY)
def archive(w: RecordId, c: RecordId, data: Version, db: DB, key: Key):
    active_category(db, w, c, data.version)
    db.run("UPDATE categories SET archived_at=?,version=version+1 WHERE id=?", now(), c)
    db.audit("category.archived", w, c)
    return dict(id=c, archived=True)


@router.post("/categories/{c}/delete", response_model=out.Removed)
@write(P.CATEGORY)
def delete_category(w: RecordId, c: RecordId, data: Confirm, db: DB, key: Key):
    active_category(db, w, c, data.version)
    check(
        not db.one("SELECT 1 FROM budgets WHERE category_id=?", c)
        and not db.one("SELECT 1 FROM transactions WHERE category_id=?", c)
        and not db.one(
            "SELECT 1 FROM transaction_revisions WHERE json_extract(snapshot,'$.category_id')=?", c
        ),
        409,
        "archive_required",
    )
    db.run("DELETE FROM categories WHERE id=?", c)
    db.audit("category.deleted", w, c)
    return dict(id=c, deleted=True)


class Entry(Body):
    kind: Literal["income", "shared_cash_expense", "privately_funded_shared_expense"]
    amount: Money
    currency: Currency
    business_date: Day
    category_id: Id
    split: Split | None = None
    payer: Id | None = None
    description: str | None = Field(default=None, max_length=500)


class Edit(Entry, Version):
    reason: Reason


class Cancel(Version):
    reason: Reason


def prepare(db, w, actor, data, old=None):
    n = positive(data.amount)
    check(data.currency == actor.currency, 422, "currency_mismatch")
    actual(actor, data.business_date)
    private = data.kind == PRIVATE
    income = data.kind == "income"
    check(
        (private and actor.kind == "shared" and data.payer) or (not private and data.payer is None),
        422,
        "invalid_payer",
    )
    category_for(
        db, w, data.category_id, "income" if income else "expense", old.category_id if old else None
    )
    shares = data.split.calculate(n) if data.split else {actor.id: n}
    scoped_members(db, w, set(shares) | ({data.payer} if private else set()))
    effects = {
        i: (a if income else 0 if private else -a, 0 if income else a, a if income else 0)
        for i, a in shares.items()
    }
    return n, n if income else 0 if private else -n, effects


@router.post("/transactions/preview", response_model=out.Preview)
def preview(w: RecordId, data: Entry, db: DB):
    actor = require_permission(db, w, P.CREATE)
    n, cash, effects = prepare(db, w, actor, data)
    return dict(
        amount=money(n),
        cash_delta=money(cash),
        currency=data.currency,
        allocations=[
            dict(
                membership_id=i,
                amount=money(e or inc),
                ownership=money(o),
                owed=money(e if data.payer and i != data.payer else 0),
            )
            for i, (o, e, inc) in effects.items()
        ],
    )


def save(db, w, data, old=None):
    args = prepare(db, w, db.actor, data, old)
    body = post(
        db,
        w,
        db.actor,
        data.kind,
        data.business_date,
        *args,
        category=data.category_id,
        payer=data.payer,
        description=data.description,
        replace=old,
        reason=data.reason if old else None,
    )
    if data.payer:
        obligations(db, w, body["id"], data.payer, body["id"], "edit" if old else "expense")
    return body


@router.post("/transactions", status_code=201, response_model=out.Posted)
@write(P.CREATE)
def add_transaction(w: RecordId, data: Entry, db: DB, key: Key):
    return save(db, w, data)


def editable(db, w, t, v):
    old = tx(db, w, t)
    check(old.creator_membership_id == db.actor.id)
    check(old.version == v and old.status == "active", 409, "stale_transaction")
    check(
        old.kind in ORDINARY
        and not db.one("SELECT 1 FROM transactions WHERE related_transaction_id=?", t)
        and not db.one(
            "SELECT 1 FROM debt_totals WHERE origin_transaction_id=? AND (paid>0 OR pending>0)", t
        ),
        409,
        "linked_correction_required",
    )
    return old


@router.patch("/transactions/{t}", response_model=out.Posted)
@write(P.EDIT)
def edit_transaction(w: RecordId, t: RecordId, data: Edit, db: DB, key: Key):
    old = editable(db, w, t, data.version)
    check(data.kind == old.kind and data.payer == old.payer, 409, "funding_locked")
    return save(db, w, data, old)


@router.post("/transactions/{t}/cancel", response_model=out.Posted)
@write(P.EDIT)
def cancel_transaction(w: RecordId, t: RecordId, data: Cancel, db: DB, key: Key):
    old = editable(db, w, t, data.version)
    db.run(
        "UPDATE transactions SET status='cancelled',version=version+1,updated_at=? WHERE id=?",
        now(),
        t,
    )
    if old.payer:
        obligations(db, w, t, old.payer, t, data.reason)
    return record(db, w, t, db.actor, "transaction.cancelled", data.reason)


@router.get("/transactions/{t}", response_model=out.Detail)
def details(w: RecordId, t: RecordId, db: DB):
    membership(db, w)
    body = snapshot(db, w, t)
    body["revisions"] = [
        dict(**json.loads(r.snapshot), actor=r.actor, reason=r.reason, created_at=r.created_at)
        for r in db.rows(
            "SELECT * FROM transaction_revisions WHERE transaction_id=? ORDER BY version", t
        )
    ]
    body["disputes"] = db.rows("SELECT * FROM transaction_disputes WHERE transaction_id=?", t)
    body["linked_ids"] = list(
        db.run("SELECT id FROM transactions WHERE related_transaction_id=?", t).scalars()
    )
    return body


@router.get("/balances", response_model=out.Balance)
def balance(w: RecordId, db: DB):
    actor = membership(db, w)
    return dict(currency=actor.currency, **balances(db, w))


class Dispute(Body):
    reason: Reason


@router.post("/transactions/{t}/disputes", response_model=out.Status)
@write()
def dispute(w: RecordId, t: RecordId, data: Dispute, db: DB, key: Key):
    row = tx(db, w, t)
    m = db.actor.id
    check(
        m == row.payer
        or db.one(
            "SELECT 1 FROM transaction_allocations WHERE transaction_id=? AND membership_id=?", t, m
        )
    )
    i = db.run(
        "INSERT INTO transaction_disputes(workspace_id,transaction_id,raised_by,reason,created_at) VALUES(?,?,?,?,?)",
        w,
        t,
        m,
        data.reason,
        now(),
    ).lastrowid
    notify(db, w, row.creator_membership_id, "dispute.opened", i, t)
    db.audit("dispute.opened", w, i)
    return dict(id=i, status="open")


@router.patch("/transactions/{t}/disputes/{i}", response_model=out.Status)
@write()
def resolve(w: RecordId, t: RecordId, i: RecordId, data: Dispute, db: DB, key: Key):
    d = one(
        db,
        "SELECT * FROM transaction_disputes WHERE workspace_id=? AND transaction_id=? AND id=?",
        w,
        t,
        i,
    )
    check(db.actor.role == "owner" or d.raised_by == db.actor.id)
    check(d.status == "open", 409, "already_resolved")
    db.run(
        "UPDATE transaction_disputes SET status='resolved',resolution=?,resolved_by=?,resolved_at=? WHERE id=?",
        data.reason,
        db.actor.id,
        now(),
        i,
    )
    notify(db, w, d.raised_by, "dispute.resolved", i, t)
    db.audit("dispute.resolved", w, i)
    return dict(id=i, status="resolved")


class Observe(Body):
    observed: Signed


class Attribution(Body):
    membership_id: Id
    delta: Signed


class Reconcile(Body):
    allocations: list[Attribution] = Field(min_length=1)
    reason: Reason


@router.post("/reconciliations", response_model=out.Reconciliation)
@write(P.RECONCILE)
def observe(w: RecordId, data: Observe, db: DB, key: Key):
    cash = signed(balances(db, w)["balance"])
    seen = signed(data.observed)
    difference = bounded(seen - cash)
    i = db.run(
        """INSERT INTO reconciliations(workspace_id,actor,observed,recorded,observed_date,created_at)
    VALUES(?,?,?,?,?,?)""",
        w,
        db.actor.id,
        seen,
        cash,
        today(db.actor),
        now(),
    ).lastrowid
    db.audit("reconciliation.observed", w, i)
    return dict(
        id=i,
        recorded=money(cash),
        observed=money(seen),
        difference=money(difference),
        currency=db.actor.currency,
    )


@router.post("/reconciliations/{i}/correct", response_model=out.Posted)
@write(P.RECONCILE)
def correct_balance(w: RecordId, i: RecordId, data: Reconcile, db: DB, key: Key):
    row = one(db, "SELECT * FROM reconciliations WHERE workspace_id=? AND id=?", w, i)
    check(
        row.correction is None and signed(balances(db, w)["balance"]) == row.recorded,
        409,
        "stale_reconciliation",
    )
    delta = row.observed - row.recorded
    changes = {a.membership_id: (signed(a.delta), 0, 0) for a in data.allocations}
    check(
        len(changes) == len(data.allocations)
        and all(v[0] for v in changes.values())
        and sum(v[0] for v in changes.values()) == delta,
        422,
        "explicit_attribution_required",
    )
    scoped_members(db, w, changes, history=True)
    n = abs(delta) or sum(max(0, v[0]) for v in changes.values())
    result = post(
        db,
        w,
        db.actor,
        "reconciliation_correction" if delta else "ownership_only_correction",
        row.observed_date,
        n,
        delta,
        changes,
        description=data.reason,
    )
    db.run("UPDATE reconciliations SET correction=? WHERE id=?", result["id"], i)
    db.audit("reconciliation.corrected", w, i)
    return result
