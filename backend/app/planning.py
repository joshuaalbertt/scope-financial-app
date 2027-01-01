from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import Field

from . import responses as out
from .common import DB, Body, RecordId, check, now
from .domain.amounts import Id, bounded, positive, signed, usage
from .services.finance import Day, Key, balances, one, today, valid_day, write
from .services.ledger import category_for, scoped_members
from .workspaces import Money, Name, Version, membership, minor, money, require_permission
from .workspaces import Permission as P

router = APIRouter(prefix="/workspaces/{w}")

Icon = Literal[
    "wallet",
    "food",
    "home",
    "transport",
    "shopping",
    "travel",
    "health",
    "education",
    "gift",
    "savings",
    "target",
    "other",
]
Color = Literal["neutral", "teal", "blue", "green", "orange", "red", "purple", "pink", "yellow"]
Year = Annotated[int, Field(strict=True, ge=1, le=9999)]
Month = Annotated[int, Field(strict=True, ge=1, le=12)]


class Style(Body):
    icon_key: Icon | None = None
    color_key: Color | None = None


class Goal(Style):
    title: Name
    scope: Literal["personal", "shared"]
    target: Money
    target_date: Day | None = None
    initial_allocation: Money = "0"


class GoalEdit(Style, Version):
    title: Name | None = None
    target: Money | None = None
    target_date: Day | None = None


class Contribution(Version):
    amount: Money


class Reallocate(Contribution):
    destination: Id
    destination_version: Id


class Confirm(Version):
    confirm: Literal[True]


def goal(db, w, g):
    return one(db, "SELECT * FROM saving_goals WHERE workspace_id=? AND id=?", w, g)


def validate_goal(db, row, v):
    check(row.version == v and row.status == "active", 409, "stale_goal")
    check(row.scope == "shared" or row.owner == db.actor.id)


def validate_date(actor, day):
    check(day is None or valid_day(day) >= today(actor), 422, "past_target_date")


def contributions(db, g):
    return {
        r.membership_id: r.n
        for r in db.rows(
            """SELECT membership_id,SUM(delta_minor) n FROM goal_contributions
      WHERE goal_id=? GROUP BY membership_id ORDER BY membership_id""",
            g,
        )
    }


def goal_view(db, row, actor):
    totals = contributions(db, row.id)
    n = sum(totals.values())
    return dict(
        id=row.id,
        title=row.title,
        scope=row.scope,
        owner=row.owner,
        status=row.status,
        version=row.version,
        currency=actor.currency,
        icon_key=row.icon_key,
        color_key=row.color_key,
        target=money(row.target_minor),
        target_date=row.target_date,
        allocated=money(n),
        progress_percent=usage(n, row.target_minor),
        my_allocation=money(totals.get(actor.id, 0)),
        past_due=bool(
            row.target_date
            and row.target_date < today(actor)
            and n < row.target_minor
            and row.status == "active"
        ),
        contributions=[dict(membership_id=m, allocated=money(x)) for m, x in totals.items()],
    )


@router.get("/goals", response_model=list[out.Goal])
def goals(w: RecordId, db: DB, include_cancelled: bool = False):
    actor = membership(db, w)
    return [
        goal_view(db, r, actor)
        for r in db.rows(
            "SELECT * FROM saving_goals WHERE workspace_id=? AND (status='active' OR ?) ORDER BY id",
            w,
            include_cancelled,
        )
    ]


@router.get("/goals/{g}", response_model=out.GoalDetail)
def goal_details(w: RecordId, g: RecordId, db: DB):
    actor = membership(db, w)
    row = goal(db, w, g)
    return dict(
        **goal_view(db, row, actor),
        history=[
            dict(
                membership_id=r.membership_id,
                actor=r.actor_membership_id,
                delta=money(r.delta_minor),
                created_at=r.created_at,
                reason=r.reason,
            )
            for r in db.rows("SELECT * FROM goal_contributions WHERE goal_id=? ORDER BY id", g)
        ],
    )


def movement(db, w, g, m, n, why):
    db.run(
        "INSERT INTO goal_contributions VALUES(NULL,?,?,?,?,?,?,?)",
        w,
        g,
        m,
        n,
        db.actor.id,
        now(),
        why,
    )


def change(db, w, g, n, why):
    m = db.actor.id
    if n > 0:
        free = next(v for v in balances(db, w)["members"] if v["membership_id"] == m)
        check(n <= signed(free["unallocated"]), 409, "insufficient_available")
        bounded(sum(contributions(db, g).values()) + n)
    else:
        check(contributions(db, g).get(m, 0) >= -n, 409, "over_release")
    movement(db, w, g, m, n, why)
    db.audit("goal." + why, w, g)


def finish(db, w, g, bump=True):
    if bump:
        db.run("UPDATE saving_goals SET version=version+1 WHERE id=?", g)
    return dict(**goal_view(db, goal(db, w, g), db.actor), balances=balances(db, w))


@router.post("/goals", status_code=201, response_model=out.GoalResult)
@write(P.GOAL)
def create_goal(w: RecordId, data: Goal, db: DB, key: Key):
    validate_date(db.actor, data.target_date)
    check(data.scope == "personal" or db.actor.kind == "shared", 422, "private_workspace")
    g = db.run(
        """INSERT INTO saving_goals(workspace_id,title,target_minor,owner,scope,target_date,icon_key,color_key,created_at)
        VALUES(?,?,?,?,?,?,?,?,?)""",
        w,
        data.title,
        positive(data.target),
        db.actor.id if data.scope == "personal" else None,
        data.scope,
        data.target_date,
        data.icon_key,
        data.color_key,
        now(),
    ).lastrowid
    db.audit("goal.created", w, g)
    if n := minor(data.initial_allocation):
        change(db, w, g, n, "initial")
    return finish(db, w, g, False)


def field(data, row, name):
    return getattr(data, name) if name in data.model_fields_set else row[name]


@router.patch("/goals/{g}", response_model=out.GoalResult)
@write(P.GOAL)
def edit_goal(w: RecordId, g: RecordId, data: GoalEdit, db: DB, key: Key):
    row = goal(db, w, g)
    validate_goal(db, row, data.version)
    day = field(data, row, "target_date")
    if day != row.target_date:
        validate_date(db.actor, day)
    db.run(
        "UPDATE saving_goals SET title=?,target_minor=?,target_date=?,icon_key=?,color_key=? WHERE id=?",
        data.title or row.title,
        positive(data.target) if data.target else row.target_minor,
        day,
        field(data, row, "icon_key"),
        field(data, row, "color_key"),
        g,
    )
    db.audit("goal.edited", w, g)
    return finish(db, w, g)


@router.post("/goals/{g}/contributions/preview", response_model=out.GoalPreview)
@router.post("/goals/{g}/release/preview", response_model=out.GoalPreview)
def preview_goal(w: RecordId, g: RecordId, data: Contribution, db: DB, request: Request):
    db.actor = require_permission(db, w, P.GOAL)
    row = goal(db, w, g)
    validate_goal(db, row, data.version)
    n = positive(data.amount)
    releasing = request.url.path.endswith("/release/preview")
    state = balances(db, w)
    free = next(r for r in state["members"] if r["membership_id"] == db.actor.id)["unallocated"]
    held = contributions(db, g).get(db.actor.id, 0)
    if releasing:
        check(held >= n, 409, "over_release")
    else:
        check(signed(free) >= n, 409, "insufficient_available")
    delta = -n if releasing else n
    return dict(
        goal=row.title,
        membership_id=db.actor.id,
        currency=db.actor.currency,
        cash=state["balance"],
        before=free,
        after=money(signed(free) - delta),
        allocation_before=money(held),
        allocation_after=money(held + delta),
    )


@router.post("/goals/{g}/contributions", response_model=out.GoalResult)
@write(P.GOAL)
def allocate(w: RecordId, g: RecordId, data: Contribution, db: DB, key: Key):
    validate_goal(db, goal(db, w, g), data.version)
    change(db, w, g, positive(data.amount), "allocate")
    return finish(db, w, g)


@router.post("/goals/{g}/release", response_model=out.GoalResult)
@write(P.GOAL)
def release(w: RecordId, g: RecordId, data: Contribution, db: DB, key: Key):
    validate_goal(db, goal(db, w, g), data.version)
    change(db, w, g, -positive(data.amount), "release")
    return finish(db, w, g)


@router.post("/goals/{g}/reallocate", response_model=out.Reallocated)
@write(P.GOAL)
def reallocate(w: RecordId, g: RecordId, data: Reallocate, db: DB, key: Key):
    check(g != data.destination, 422, "same_goal")
    validate_goal(db, goal(db, w, g), data.version)
    validate_goal(db, goal(db, w, data.destination), data.destination_version)
    n = positive(data.amount)
    change(db, w, g, -n, "release")
    change(db, w, data.destination, n, "allocate")
    return dict(source=finish(db, w, g), destination=finish(db, w, data.destination))


@router.post("/goals/{g}/cancel", response_model=out.GoalResult)
@write(P.GOAL)
def cancel_goal(w: RecordId, g: RecordId, data: Confirm, db: DB, key: Key):
    validate_goal(db, goal(db, w, g), data.version)
    for m, n in contributions(db, g).items():
        if n:
            movement(db, w, g, m, -n, "cancel")
    db.run("UPDATE saving_goals SET status='cancelled' WHERE id=?", g)
    db.audit("goal.cancelled", w, g)
    return finish(db, w, g)


class Budget(Style):
    title: Name
    limit: Money
    category_id: Id
    membership_id: Id | None = None
    year: Year
    month: Month


class BudgetEdit(Style, Version):
    title: Name | None = None
    limit: Money | None = None
    category_id: Id | None = None
    year: Year | None = None
    month: Month | None = None


def budget(db, w, b):
    return one(db, "SELECT * FROM budgets WHERE workspace_id=? AND id=?", w, b)


def usage_view(spent, limit):
    return dict(
        spent=money(spent),
        limit=money(limit) if limit is not None else None,
        remaining=money(limit - spent) if limit is not None else None,
        usage_percent=usage(spent, limit),
        exceeded=limit is not None and spent > limit,
    )


def budget_view(db, row, currency):
    values = db.run(
        """SELECT a.expense_delta_minor FROM transaction_allocations a JOIN transactions t ON a.transaction_id=t.id
      WHERE t.status='active' AND t.workspace_id=? AND t.category_id=? AND substr(t.business_date,1,7)=?
      AND (? IS NULL OR a.membership_id=?)""",
        row.workspace_id,
        row.category_id,
        f"{row.year:04}-{row.month:02}",
        row.membership_id,
        row.membership_id,
    )
    return dict(
        id=row.id,
        title=row.title,
        currency=currency,
        category_id=row.category_id,
        membership_id=row.membership_id,
        scope="workspace" if row.membership_id is None else "member",
        version=row.version,
        status=row.status,
        year=row.year,
        month=row.month,
        icon_key=row.icon_key,
        color_key=row.color_key,
        **usage_view(sum(values.scalars()), row.limit_minor),
    )


@router.get("/budgets", response_model=list[out.Budget])
def budgets(w: RecordId, db: DB, include_archived: bool = False):
    actor = membership(db, w)
    return [
        budget_view(db, r, actor.currency)
        for r in db.rows(
            "SELECT * FROM budgets WHERE workspace_id=? AND (status='active' OR ?) ORDER BY id",
            w,
            include_archived,
        )
    ]


@router.get("/budgets/{b}", response_model=out.Budget)
def budget_details(w: RecordId, b: RecordId, db: DB):
    actor = membership(db, w)
    return budget_view(db, budget(db, w, b), actor.currency)


@router.post("/budgets", status_code=201, response_model=out.Budget)
@write(P.BUDGET)
def create_budget(w: RecordId, data: Budget, db: DB, key: Key):
    category_for(db, w, data.category_id, "expense")
    if data.membership_id:
        scoped_members(db, w, [data.membership_id])
    b = db.run(
        """INSERT INTO budgets(workspace_id,category_id,membership_id,year,month,title,limit_minor,icon_key,color_key,created_at)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",
        w,
        data.category_id,
        data.membership_id,
        data.year,
        data.month,
        data.title,
        minor(data.limit),
        data.icon_key,
        data.color_key,
        now(),
    ).lastrowid
    db.audit("budget.created", w, b)
    return budget_view(db, budget(db, w, b), db.actor.currency)


def active_budget(db, w, b, v):
    row = budget(db, w, b)
    check(row.status == "active" and row.version == v, 409, "stale_budget")
    return row


@router.patch("/budgets/{b}", response_model=out.Budget)
@write(P.BUDGET)
def edit_budget(w: RecordId, b: RecordId, data: BudgetEdit, db: DB, key: Key):
    row = active_budget(db, w, b, data.version)
    c = data.category_id or row.category_id
    category_for(db, w, c, "expense", row.category_id)
    db.run(
        """UPDATE budgets SET title=?,limit_minor=?,category_id=?,year=?,month=?,icon_key=?,color_key=?,version=version+1 WHERE id=?""",
        data.title or row.title,
        minor(data.limit) if data.limit is not None else row.limit_minor,
        c,
        data.year or row.year,
        data.month or row.month,
        field(data, row, "icon_key"),
        field(data, row, "color_key"),
        b,
    )
    db.audit("budget.edited", w, b)
    return budget_view(db, budget(db, w, b), db.actor.currency)


@router.post("/budgets/{b}/archive", response_model=out.Status)
@write(P.BUDGET)
def archive_budget(w: RecordId, b: RecordId, data: Version, db: DB, key: Key):
    active_budget(db, w, b, data.version)
    db.run("UPDATE budgets SET status='archived',version=version+1 WHERE id=?", b)
    db.audit("budget.archived", w, b)
    return dict(id=b, status="archived")
