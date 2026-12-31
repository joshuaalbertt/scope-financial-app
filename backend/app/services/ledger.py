"""Posting and obligation adjustments. Each write shares the caller's BEGIN IMMEDIATE."""

import json

from ..common import check, now
from ..domain.amounts import bounded
from ..workspaces import money
from .finance import balances, notify, one

CASH = "shared_cash_expense"
PRIVATE = "privately_funded_shared_expense"
ORDINARY = ("income", CASH, PRIVATE)


def tx(db, w, t):
    return one(db, "SELECT * FROM transactions WHERE workspace_id=? AND id=?", w, t)


def parts(db, t):
    return [
        dict(
            membership_id=r.membership_id,
            amount=money(r.share_minor),
            ownership=money(r.ownership_delta_minor),
            expense=money(r.expense_delta_minor),
            income=money(r.income_delta_minor),
        )
        for r in db.rows(
            "SELECT * FROM transaction_allocations WHERE transaction_id=? ORDER BY membership_id", t
        )
    ]


def brief(row):
    return dict(
        id=row.id,
        kind=row.kind,
        amount=money(row.amount_minor),
        currency=row.currency,
        cash_delta=money(row.cash_minor),
        category_id=row.category_id,
        business_date=row.business_date,
        creator_membership_id=row.creator_membership_id,
        payer=row.payer,
        description=row.description,
        related_transaction_id=row.related_transaction_id,
        version=row.version,
        status=row.status,
    )


def snapshot(db, w, t):
    return dict(**brief(tx(db, w, t)), allocations=parts(db, t))


def record(db, w, t, actor, event, reason=None, previous=()):
    body = snapshot(db, w, t)
    db.run(
        "INSERT INTO transaction_revisions VALUES(?,?,?,?,?,?)",
        t,
        body["version"],
        actor.id,
        json.dumps(body),
        reason,
        now(),
    )
    db.audit(event, w, t)
    affected = {x["membership_id"] for x in body["allocations"]} | set(previous)
    if body["payer"]:
        affected.add(body["payer"])
    for m in affected - {actor.id}:
        notify(db, w, m, event, t, body["version"])
    body["shortfalls"] = balances(db, w)["shortfalls"]
    return body


def post(
    db,
    w,
    actor,
    kind,
    day,
    amount,
    cash,
    changes,
    *,
    category=None,
    payer=None,
    description=None,
    related=None,
    replace=None,
    reason=None,
):
    check(sum(v[0] for v in changes.values()) == cash, 409, "invalid_cash_effect")
    check(bounded(amount) > 0, 422, "zero_amount")
    bounded(cash)
    ts = now()
    funding = "private" if payer else "workspace"
    previous = []
    if replace:
        t = replace.id
        previous = [p["membership_id"] for p in parts(db, t)]
        db.run(
            """UPDATE transactions SET amount_minor=?,business_date=?,category_id=?,description=?,cash_minor=?,
        updated_at=?,version=version+1 WHERE id=?""",
            amount,
            day,
            category,
            description,
            cash,
            ts,
            t,
        )
        db.run("DELETE FROM transaction_allocations WHERE transaction_id=?", t)
    else:
        t = db.run(
            """INSERT INTO transactions(workspace_id,creator_membership_id,kind,funding_source,amount_minor,currency,
        business_date,status,created_at,updated_at,category_id,payer,related_transaction_id,description,cash_minor)
        VALUES(?,?,?,?,?,?,?,'active',?,?,?,?,?,?,?)""",
            w,
            actor.id,
            kind,
            funding,
            amount,
            actor.currency,
            day,
            ts,
            ts,
            category,
            payer,
            related,
            description,
            cash,
        ).lastrowid
    for m, (ownership, expense, income) in changes.items():
        share = abs(expense or income or ownership)
        db.run(
            "INSERT INTO transaction_allocations VALUES(?,?,?,?,?,?,?)",
            w,
            t,
            m,
            share,
            ownership,
            expense,
            income,
        )
    return record(
        db,
        w,
        t,
        actor,
        "transaction.edited" if replace else "transaction.created",
        reason,
        previous,
    )


def obligations(db, w, origin, payer, link, reason):
    """Set the net amount still due for each pair. Never rewrite a confirmed payment."""
    shares = {
        r.membership_id: r.total
        for r in db.rows(
            """SELECT a.membership_id,SUM(a.expense_delta_minor) total
        FROM transaction_allocations a JOIN transactions t ON t.id=a.transaction_id
        WHERE t.workspace_id=? AND (t.id=? OR t.related_transaction_id=?) AND t.status='active'
        GROUP BY a.membership_id""",
            w,
            origin,
            origin,
        )
    }
    debts = {
        (r.creditor, r.debtor): r
        for r in db.rows("SELECT * FROM debt_totals WHERE origin_transaction_id=?", origin)
    }
    for m in (set(shares) | {i for pair in debts for i in pair}) - {payer}:
        forward = debts.get((payer, m))
        reverse = debts.get((m, payer))
        net = bounded(
            shares.get(m, 0) - (forward.paid if forward else 0) + (reverse.paid if reverse else 0)
        )
        for creditor, debtor, row, remaining in [
            (payer, m, forward, max(0, net)),
            (m, payer, reverse, max(0, -net)),
        ]:
            if row:
                delta = bounded(row.paid + remaining) - row.principal
                if delta:
                    db.run(
                        "INSERT INTO debt_adjustments(workspace_id,debt_id,related_transaction_id,delta_minor,reason,created_at) VALUES(?,?,?,?,?,?)",
                        w,
                        row.id,
                        link,
                        delta,
                        reason,
                        now(),
                    )
                    db.audit("debt.adjusted", w, row.id)
            elif remaining:
                new = db.run(
                    """INSERT INTO debts(workspace_id,origin_transaction_id,creditor,debtor,original_minor,created_at,reversed_from)
                VALUES(?,?,?,?,?,?,?)""",
                    w,
                    origin,
                    creditor,
                    debtor,
                    remaining,
                    now(),
                    forward.id if creditor != payer and forward else None,
                ).lastrowid
                db.run("UPDATE debts SET created_by_tx=? WHERE id=?", link, new)
                db.audit("debt.opened", w, new)
    db.run(
        """UPDATE debt_reminders SET status='cancelled',processed_at=? WHERE status='pending'
        AND debt_id IN (SELECT id FROM debt_totals WHERE origin_transaction_id=? AND principal=paid)""",
        now(),
        origin,
    )


def scoped_members(db, w, ids, *, history=False):
    permitted = set(
        db.run(
            "SELECT id FROM memberships WHERE workspace_id=? AND (status='active' OR ?)", w, history
        ).scalars()
    )
    check(set(ids) <= permitted, 422, "invalid_membership")


def category_for(db, w, c, direction, allow_old=None):
    row = one(db, "SELECT * FROM categories WHERE workspace_id=? AND id=?", w, c)
    check(
        row.direction == direction and (row.archived_at is None or c == allow_old),
        422,
        "invalid_category",
    )
    return row
