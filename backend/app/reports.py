"""One period calculation for Home, report drill-down and exported summaries."""

import calendar
from collections import defaultdict
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from . import responses as out
from .common import DB, RecordId
from .planning import usage_view
from .services.finance import one, today
from .services.ledger import scoped_members
from .workspaces import Permission as P
from .workspaces import membership, money, require_permission

router = APIRouter(prefix="/workspaces/{w}")
Year = Annotated[int, Query(ge=1, le=9999)]
Month = Annotated[int, Query(ge=1, le=12)]
FilterId = Annotated[int, Query(gt=0, le=2**63 - 1)]


def period(year, month):
    first = month or 1
    last = month or 12
    return date(year, first, 1).isoformat(), date(
        year, last, calendar.monthrange(year, last)[1]
    ).isoformat()


def calendar_periods(db, w, actor):
    stamp = today(actor)
    months = {stamp[:7]}
    months.update(
        db.run(
            """SELECT substr(business_date,1,7) FROM transactions WHERE workspace_id=?
        UNION SELECT substr(business_date,1,7) FROM opening_balances WHERE workspace_id=?
        UNION SELECT substr(p.payment_date,1,7) FROM debt_payments p JOIN debts d ON d.id=p.debt_id WHERE d.workspace_id=? AND p.payment_date IS NOT NULL AND p.status='confirmed'
        UNION SELECT printf('%04d-%02d',year,month) FROM budgets WHERE workspace_id=?""",
            w,
            w,
            w,
            w,
        ).scalars()
    )
    return dict(
        current=stamp[:7],
        months=sorted(months, reverse=True),
        years=sorted({int(x[:4]) for x in months}, reverse=True),
    )


@router.get("/periods", response_model=out.Periods)
def periods(w: RecordId, db: DB):
    return calendar_periods(db, w, membership(db, w))


def ledger_rows(db, w, end, member=None):
    if member:
        scoped_members(db, w, [member], history=True)
    return db.rows(
        """SELECT t.id,t.kind,t.business_date,t.category_id,t.description,c.name category,
        a.membership_id,a.income_delta_minor income,a.expense_delta_minor expense,a.ownership_delta_minor movement
        FROM transactions t JOIN transaction_allocations a ON a.transaction_id=t.id
        LEFT JOIN categories c ON c.id=t.category_id
        WHERE t.workspace_id=? AND t.status='active' AND t.business_date<=? AND (? IS NULL OR a.membership_id=?)
        ORDER BY t.business_date DESC,t.id DESC,a.membership_id""",
        w,
        end,
        member,
        member,
    )


def rollup(rows):
    txs = {}
    for r in rows:
        item = txs.setdefault(
            r.id,
            dict(
                id=r.id,
                kind=r.kind,
                business_date=r.business_date,
                category_id=r.category_id,
                category=r.category,
                description=r.description,
                income=0,
                expense=0,
                movement=0,
            ),
        )
        for k in ("income", "expense", "movement"):
            item[k] += r[k]
    return list(txs.values())


def display(row):
    return {k: money(v) if k in ("income", "expense", "movement") else v for k, v in row.items()}


def summarize(db, w, actor, year, month, member):
    start, end = period(year, month)
    rows = ledger_rows(db, w, end, member)
    baseline = one(db, "SELECT * FROM opening_balances WHERE workspace_id=?", w)
    openings = dict(
        db.run(
            "SELECT membership_id,amount_minor FROM opening_shares WHERE workspace_id=?", w
        ).all()
    )
    by_member = {
        x: dict(
            membership_id=x,
            starting=openings.get(x, 0) if baseline.business_date < start else 0,
            opening=openings.get(x, 0) if start <= baseline.business_date <= end else 0,
            income=0,
            expense=0,
            movement=0,
        )
        for x in db.run(
            "SELECT id FROM memberships WHERE workspace_id=? AND (? IS NULL OR id=?)",
            w,
            member,
            member,
        ).scalars()
    }
    for r in rows:
        bucket = by_member[r.membership_id]
        if r.business_date < start:
            bucket["starting"] += r.movement
        else:
            for k in ("income", "expense", "movement"):
                bucket[k] += r[k]
    for bucket in by_member.values():
        bucket["ending"] = bucket["starting"] + bucket["opening"] + bucket["movement"]

    def total(key):
        return sum(x[key] for x in by_member.values())

    entries = rollup(r for r in rows if r.business_date >= start)
    grouped = defaultdict(int)
    trend = defaultdict(lambda: dict(income=0, expense=0, movement=0))
    for row in entries:
        if row["category_id"] is not None or row["expense"]:
            grouped[row["category_id"]] += row["expense"]
        bucket = trend[row["business_date"][: 10 if month else 7]]
        for k in bucket:
            bucket[k] += row[k]

    def movement(kind):
        return sum(row["movement"] for row in entries if row["kind"] == kind)

    categories = {
        r.id: r.name
        for r in db.rows(
            "SELECT id,name FROM categories WHERE workspace_id=? AND direction='expense'", w
        )
    }
    limits = {}
    if month:
        limits = {
            r.category_id: r.limit_minor
            for r in db.rows(
                """SELECT * FROM budgets WHERE workspace_id=? AND membership_id IS ?
           AND year=? AND month=? AND status='active'""",
                w,
                member,
                year,
                month,
            )
        }
    ranked = [
        dict(
            category_id=i,
            category=categories.get(i, "Transfer fees"),
            **usage_view(grouped[i], limits.get(i)),
        )
        for i in sorted(set(grouped) | set(categories), key=lambda x: (-grouped[x], x or 0))
        if i is None or i in categories
    ]
    payments = db.run(
        """SELECT p.amount_minor FROM debt_payments p JOIN debts d ON d.id=p.debt_id
        WHERE d.workspace_id=? AND p.status='confirmed' AND p.payment_date BETWEEN ? AND ?
        AND (? IS NULL OR ? IN (d.debtor,d.creditor))""",
        w,
        start,
        end,
        member,
        member,
    ).scalars()
    payments = sum(payments)
    positive_spending = sorted(
        (r for r in entries if r["expense"] > 0), key=lambda r: -r["expense"]
    )
    return dict(
        workspace_id=w,
        currency=actor.currency,
        member=member,
        start=start,
        end=end,
        empty=not entries and not payments,
        starting_balance=money(total("starting")),
        opening=money(total("opening")),
        income=money(total("income")),
        expense=money(total("expense")),
        net_cash_flow=money(total("movement")),
        ending_balance=money(total("ending")),
        transfer_in=money(movement("transfer_in")),
        transfer_out=money(-movement("transfer_out")),
        refunds=money(
            -sum(x["expense"] for x in entries if x["kind"] in ("cash_refund", "private_refund"))
        ),
        confirmed_private_payments=money(payments),
        reconciliation=money(movement("reconciliation_correction")),
        members=[
            {k: money(v) if k != "membership_id" else v for k, v in row.items()}
            for row in by_member.values()
        ],
        trends=[dict(period=stamp, **display(trend[stamp])) for stamp in sorted(trend)],
        top_categories=[x for x in ranked if grouped[x["category_id"]] > 0],
        categories=ranked,
        top_transactions=[display(x) for x in positive_spending],
        budget_left=money(sum(n - grouped[i] for i, n in limits.items())) if limits else None,
    )


@router.get("/reports/monthly", response_model=out.Report)
def monthly(w: RecordId, year: Year, month: Month, db: DB, member: FilterId | None = None):
    return summarize(db, w, require_permission(db, w, P.REPORT), year, month, member)


@router.get("/reports/annual", response_model=out.Report)
def annual(w: RecordId, year: Year, db: DB, member: FilterId | None = None):
    return summarize(db, w, require_permission(db, w, P.REPORT), year, None, member)


@router.get("/reports/breakdown", response_model=out.Breakdown)
def breakdown(
    w: RecordId,
    year: Year,
    db: DB,
    month: Month | None = None,
    member: FilterId | None = None,
    category: FilterId | None = None,
    kind: str | None = None,
):
    actor = require_permission(db, w, P.REPORT)
    start, end = period(year, month)
    selected = [
        r
        for r in ledger_rows(db, w, end, member)
        if r.business_date >= start
        and (not category or r.category_id == category)
        and (not kind or r.kind == kind)
    ]
    return dict(currency=actor.currency, items=[display(x) for x in rollup(selected)])


@router.get("/home", response_model=out.Home)
def home(w: RecordId, year: Year, month: Month, db: DB, member: FilterId | None = None):
    actor = membership(db, w)
    data = summarize(db, w, actor, year, month, member)
    return {
        k: data[k]
        for k in (
            "currency",
            "member",
            "start",
            "end",
            "empty",
            "income",
            "expense",
            "net_cash_flow",
            "ending_balance",
            "budget_left",
        )
    }
