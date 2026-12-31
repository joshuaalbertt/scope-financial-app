"""Linked corrections and refunds preserve original transactions and settled payments."""

from fastapi import APIRouter

from .common import DB, Body, RecordId, check
from .debts import view
from .domain.amounts import Split, bounded, distribute, positive
from .services.finance import Day, Key, Reason, actual, write
from .services.ledger import ORDINARY, obligations, post, scoped_members, tx
from .workspaces import Money, minor, require_permission
from .workspaces import Permission as P

router = APIRouter(prefix="/workspaces/{w}/transactions/{t}")


class Refund(Body):
    amount: Money
    business_date: Day
    split: Split | None = None
    description: Reason | None = None


class Adjustment(Body):
    corrected_amount: Money
    split: Split | None = None
    business_date: Day
    reason: Reason


def apply(db, w, t, data, refund):
    old = tx(db, w, t)
    actor = db.actor
    check(old.status == "active" and old.kind in ORDINARY, 409, "not_adjustable")
    check(actual(actor, data.business_date) >= old.business_date, 422, "before_original")
    if refund:
        check(old.kind != "income", 422, "expense_required")
    else:
        former = db.one(
            "SELECT id FROM memberships WHERE id=? AND status!='active'", old.creator_membership_id
        )
        check(actor.id == old.creator_membership_id or (actor.role == "owner" and former))
    income = old.kind == "income"
    current = {}
    returned = {}
    for r in db.rows(
        """SELECT a.*,t.kind FROM transaction_allocations a JOIN transactions t ON a.transaction_id=t.id
       WHERE t.workspace_id=? AND (t.id=? OR t.related_transaction_id=?) AND t.status='active'""",
        w,
        t,
        t,
    ):
        m = r.membership_id
        if r.kind in ("cash_refund", "private_refund"):
            returned[m] = returned.get(m, 0) - r.expense_delta_minor
        else:
            current[m] = current.get(m, 0) + r.income_delta_minor + r.expense_delta_minor
    total = sum(current.values())
    refunded = sum(returned.values())
    if refund:
        amount = positive(data.amount)
        check(amount + refunded <= total, 409, "excess_refund")
        if data.split:
            shares = data.split.calculate(amount)
        else:
            shares = distribute(amount, current)
            # On repeated small refunds, cap rounded shares at the remaining entitlement.
            available = {i: max(0, v - returned.get(i, 0)) for i, v in current.items()}
            if any(x > available[i] for i, x in shares.items()):
                shares = distribute(amount, available)
        deltas = {i: -v for i, v in shares.items()}
        kind = "private_refund" if old.payer else "cash_refund"
        reason = data.description or "refund"
    else:
        revised = minor(data.corrected_amount)
        check(revised >= refunded, 409, "below_refunded_total")
        check(data.split or total > 0, 422, "split_required")
        target = data.split.calculate(revised) if data.split else distribute(revised, current)
        deltas = {i: target.get(i, 0) - current.get(i, 0) for i in current.keys() | target.keys()}
        amount = abs(revised - total) or sum(max(0, n) for n in deltas.values())
        kind = "linked_income_correction" if income else "linked_expense_correction"
        reason = data.reason
    scoped_members(db, w, set(deltas) - set(current))
    cash = bounded(0 if old.payer else sum(deltas.values()) * (1 if income else -1))
    effects = {
        m: (0 if old.payer else n if income else -n, 0 if income else n, n if income else 0)
        for m, n in deltas.items()
    }
    result = post(
        db,
        w,
        actor,
        kind,
        data.business_date,
        amount,
        cash,
        effects,
        category=old.category_id,
        payer=old.payer,
        related=t,
        description=reason,
    )
    if old.payer:
        obligations(db, w, t, old.payer, result["id"], reason)
        result["debts"] = [
            view(row)
            for row in db.rows("SELECT * FROM debt_totals WHERE origin_transaction_id=?", t)
        ]
        db.run(
            """UPDATE debt_reminders SET status='cancelled',processed_at=unixepoch() WHERE status='pending'
           AND debt_id IN (SELECT id FROM debt_totals WHERE origin_transaction_id=? AND paid=principal)""",
            t,
        )
    return result


@router.post("/refunds/preview")
def refund_preview(w: RecordId, t: RecordId, data: Refund, db: DB):
    db.actor = require_permission(db, w, P.CREATE)
    db.run("SAVEPOINT preview")
    try:
        result = apply(db, w, t, data, True)
        # Do not expose provisional identifiers.
        for row in result.get("debts", []):
            row.pop("id")
        return {
            k: result[k]
            for k in ("amount", "currency", "cash_delta", "allocations", "debts")
            if k in result
        }
    finally:
        db.run("ROLLBACK TO preview")
        db.run("RELEASE preview")


@router.post("/refunds", status_code=201)
@write(P.CREATE)
def refund(w: RecordId, t: RecordId, data: Refund, db: DB, key: Key):
    return apply(db, w, t, data, True)


@router.post("/corrections", status_code=201)
@write(P.EDIT)
def correction(w: RecordId, t: RecordId, data: Adjustment, db: DB, key: Key):
    return apply(db, w, t, data, False)
