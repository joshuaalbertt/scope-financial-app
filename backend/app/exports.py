"""Shared selection for preview and download. Current rights are checked on both calls."""

import csv
import io
import re
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Response

from . import responses as out
from .common import DB, RecordId, check
from .debts import payment_view, view
from .planning import budget_view, goal_view
from .reports import FilterId, Month, Year, period, summarize
from .services.ledger import brief, parts, scoped_members
from .transfers import visible_transfers
from .workspaces import Permission as P
from .workspaces import money, permissions, require_permission

router = APIRouter(prefix="/workspaces/{w}")
Dataset = Literal[
    "all",
    "transactions",
    "allocations",
    "budgets",
    "goals",
    "contributions",
    "debts",
    "payments",
    "adjustments",
    "settings",
    "categories",
    "transfers",
    "reports",
]
Format = Literal["csv", "json"]


def collect(db, w, actor, year, month, member, dataset):
    start, end = period(year, month)
    if member:
        scoped_members(db, w, [member], history=True)
    output = {}

    def want(name):
        return dataset in ("all", name)

    if want("transactions") or want("allocations"):
        txs = db.rows(
            """SELECT * FROM transactions t WHERE workspace_id=? AND business_date BETWEEN ? AND ?
        AND (? IS NULL OR EXISTS(SELECT 1 FROM transaction_allocations a WHERE a.transaction_id=t.id AND a.membership_id=?))
        ORDER BY business_date,id""",
            w,
            start,
            end,
            member,
            member,
        )
        if want("transactions"):
            output["transactions"] = [brief(r) for r in txs]
        if want("allocations"):
            output["allocations"] = [
                dict(transaction_id=t.id, **p)
                for t in txs
                for p in parts(db, t.id)
                if member is None or p["membership_id"] == member
            ]
    if want("budgets"):
        output["budgets"] = [
            budget_view(db, r, actor.currency)
            for r in db.rows(
                """SELECT * FROM budgets WHERE workspace_id=? AND year=?
        AND (? IS NULL OR month=?) AND (? IS NULL OR membership_id=?) ORDER BY id""",
                w,
                year,
                month,
                month,
                member,
                member,
            )
        ]
    if want("goals") or want("contributions"):

        def within(stamp):
            day = datetime.fromtimestamp(stamp, ZoneInfo(actor.timezone)).date().isoformat()
            return start <= day <= end

        rows = db.rows(
            "SELECT * FROM goal_contributions WHERE workspace_id=? AND (? IS NULL OR membership_id=?) ORDER BY id",
            w,
            member,
            member,
        )
        selected = [x for x in rows if within(x.created_at)]
        if want("contributions"):
            output["contributions"] = [
                dict(
                    goal_id=x.goal_id,
                    membership_id=x.membership_id,
                    delta=money(x.delta_minor),
                    reason=x.reason,
                    created_at=x.created_at,
                )
                for x in selected
            ]
        if want("goals"):
            ids = {x.goal_id for x in selected}
            output["goals"] = []
            for r in db.rows("SELECT * FROM saving_goals WHERE workspace_id=? ORDER BY id", w):
                if r.id in ids or (
                    r.created_at and within(r.created_at) and (member is None or r.owner == member)
                ):
                    item = goal_view(db, r, actor)
                    item.pop("contributions")
                    item.pop("my_allocation")
                    output["goals"].append(item)
    if want("debts") or want("payments") or want("adjustments"):
        debts = db.rows(
            """SELECT d.*,t.business_date FROM debt_totals d JOIN transactions t ON d.origin_transaction_id=t.id
          WHERE d.workspace_id=? AND (? IS NULL OR ? IN (d.creditor,d.debtor)) ORDER BY d.id""",
            w,
            member,
            member,
        )
        payments = db.rows(
            """SELECT p.* FROM debt_payments p JOIN debts d ON p.debt_id=d.id WHERE d.workspace_id=?
          AND p.payment_date BETWEEN ? AND ? AND (? IS NULL OR ? IN (d.creditor,d.debtor)) ORDER BY p.id""",
            w,
            start,
            end,
            member,
            member,
        )
        adjustments = db.rows(
            """SELECT a.* FROM debt_adjustments a JOIN debts d ON a.debt_id=d.id JOIN transactions t ON a.related_transaction_id=t.id
          WHERE a.workspace_id=? AND t.business_date BETWEEN ? AND ? AND (? IS NULL OR ? IN (d.creditor,d.debtor)) ORDER BY a.id""",
            w,
            start,
            end,
            member,
            member,
        )
        refs = {p.debt_id for p in payments + adjustments}
        if want("debts"):
            output["debts"] = [
                view(d) for d in debts if start <= d.business_date <= end or d.id in refs
            ]
        if want("payments"):
            output["payments"] = [payment_view(p) for p in payments]
        if want("adjustments"):
            output["adjustments"] = [
                dict(
                    debt_id=a.debt_id,
                    transaction_id=a.related_transaction_id,
                    delta=money(a.delta_minor),
                    reason=a.reason,
                )
                for a in adjustments
            ]
    if want("settings"):
        output["settings"] = [
            dict(name=actor.name, currency=actor.currency, timezone=actor.timezone, kind=actor.kind)
        ]
    if want("categories"):
        output["categories"] = [
            dict(r)
            for r in db.rows(
                "SELECT id,name,direction,archived_at FROM categories WHERE workspace_id=? ORDER BY id",
                w,
            )
        ]
    if want("transfers"):
        output["transfers"] = visible_transfers(db, w, start, end, member)
    if want("reports"):
        allowed = P.REPORT in permissions(db, actor)
        check(allowed or dataset == "all")
        if allowed:
            report = summarize(db, w, actor, year, month, member)
            output["reports"] = [{k: v for k, v in report.items() if not isinstance(v, list)}]
            output["report_members"] = report["members"]
            output["report_categories"] = report["categories"]
            output["trends"] = report["trends"]
    return output


def safe(key, value):
    # Protect text cells, including formulas disguised with leading whitespace.
    if (
        key
        not in (
            "name",
            "title",
            "description",
            "category",
            "other_name",
            "reason",
            "rejection_reason",
            "timezone",
        )
        and isinstance(value, str)
        and re.fullmatch(r"-[0-9]+\.[0-9]{2}", value)
    ):
        return value
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def as_csv(output, meta):
    stream = io.StringIO(newline="")
    keys = sorted({k for rows in output.values() for row in rows for k in row} - set(meta))
    writer = csv.DictWriter(stream, fieldnames=["dataset", *meta, *keys])
    writer.writeheader()
    for name, rows in output.items():
        for row in rows:
            writer.writerow({k: safe(k, v) for k, v in dict(row, **meta, dataset=name).items()})
    return stream.getvalue()


def select(db, w, year, month, member, dataset, format):
    actor = require_permission(db, w, P.EXPORT)
    output = collect(db, w, actor, year, month, member, dataset)
    start, end = period(year, month)
    meta = dict(
        workspace_id=w, currency=actor.currency, start=start, end=end, member=member, format=format
    )
    return meta, output


@router.get("/exports/preview", response_model=out.ExportPreview)
def export_preview(
    w: RecordId,
    year: Year,
    db: DB,
    month: Month | None = None,
    member: FilterId | None = None,
    dataset: Dataset = "all",
    format: Format = "json",
):
    meta, output = select(db, w, year, month, member, dataset, format)
    return dict(
        **meta,
        dataset=dataset,
        counts={k: len(rows) for k, rows in output.items()},
        sample={k: rows[:3] for k, rows in output.items()},
    )


@router.get(
    "/exports",
    response_model=out.Export,
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
def export(
    response: Response,
    w: RecordId,
    year: Year,
    db: DB,
    month: Month | None = None,
    member: FilterId | None = None,
    dataset: Dataset = "all",
    format: Format = "json",
):
    meta, output = select(db, w, year, month, member, dataset, format)
    db.audit("export." + dataset + "." + format, w)
    headers = {
        "Content-Disposition": f'attachment; filename="scope-{w}-{meta["start"]}-{dataset}.{format}"'
    }
    if format == "json":
        response.headers.update(headers)
        return dict(**meta, dataset=dataset, data=output)
    return Response(as_csv(output, meta), headers=headers, media_type="text/csv")
