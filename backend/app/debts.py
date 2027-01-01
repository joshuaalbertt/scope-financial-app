"""Claims are private settlements. No ledger cash movement is generated."""

import asyncio

from fastapi import APIRouter
from sqlalchemy.exc import OperationalError

from . import responses as out
from .common import DB, Body, RecordId, check, now, transaction
from .domain.amounts import Id, positive
from .services.finance import Day, Key, Reason, actual, notify, one, write
from .workspaces import Money, membership, money

router = APIRouter()
base = "/workspaces/{w}/debts"


def debt(db, w, d):
    return one(db, "SELECT * FROM debt_totals WHERE workspace_id=? AND id=?", w, d)


def view(r):
    return dict(
        id=r.id,
        transaction_id=r.origin_transaction_id,
        created_by_transaction_id=r.created_by_tx or r.origin_transaction_id,
        creditor=r.creditor,
        debtor=r.debtor,
        original=money(r.original_minor),
        adjusted=money(r.principal),
        confirmed=money(r.paid),
        pending=money(r.pending),
        outstanding=money(r.principal - r.paid),
        reversed_from=r.reversed_from,
        status="pending" if r.pending else "settled" if r.principal == r.paid else "open",
    )


def debt_list(db, w, member=None):
    return [
        view(r)
        for r in db.rows(
            """SELECT * FROM debt_totals WHERE workspace_id=?
     AND (? IS NULL OR ? IN (creditor,debtor)) ORDER BY id DESC""",
            w,
            member,
            member,
        )
    ]


@router.get(base, response_model=out.Debts)
def debts(w: RecordId, db: DB):
    actor = membership(db, w)
    result = debt_list(db, w)
    totals = {}
    for r in db.rows(
        "SELECT * FROM debt_totals WHERE workspace_id=? AND ? IN (creditor,debtor)", w, actor.id
    ):
        owed = r.creditor == actor.id
        other = r.debtor if owed else r.creditor
        bucket = totals.setdefault(other, dict(you_owe=0, you_are_owed=0))
        bucket["you_are_owed" if owed else "you_owe"] += r.principal - r.paid
    return dict(
        currency=actor.currency,
        items=result,
        by_member=[
            dict(membership_id=i, **{k: money(a) for k, a in v.items()}) for i, v in totals.items()
        ],
    )


def payment_view(r):
    return dict(
        id=r.id,
        debt_id=r.debt_id,
        amount=money(r.amount_minor),
        status=r.status,
        submitted_by=r.submitted_by,
        payment_date=r.payment_date,
        decided_by=r.decided_by,
        decided_at=r.decided_at,
        rejection_reason=r.rejection_reason,
    )


@router.get(base + "/{d}", response_model=out.DebtDetail)
def debt_detail(w: RecordId, d: RecordId, db: DB):
    member = membership(db, w)
    row = debt(db, w, d)
    return dict(
        **view(row),
        currency=member.currency,
        payments=[
            payment_view(r)
            for r in db.rows("SELECT * FROM debt_payments WHERE debt_id=? ORDER BY id", d)
        ],
        adjustments=[
            dict(
                delta=money(r.delta_minor), transaction_id=r.related_transaction_id, reason=r.reason
            )
            for r in db.rows("SELECT * FROM debt_adjustments WHERE debt_id=? ORDER BY id", d)
        ],
    )


class Payment(Body):
    amount: Money
    payment_date: Day


@router.post(base + "/{d}/payments", status_code=201, response_model=out.Claim)
@write(party=True)
def submit_payment(w: RecordId, d: RecordId, data: Payment, db: DB, key: Key):
    row = debt(db, w, d)
    check(row.debtor == db.actor.id)
    n = positive(data.amount)
    check(n <= row.principal - row.paid - row.pending, 409, "overpayment")
    day = actual(db.actor, data.payment_date)
    check(
        day
        >= one(
            db,
            "SELECT business_date FROM transactions WHERE id=?",
            row.created_by_tx or row.origin_transaction_id,
        ).business_date,
        422,
        "before_expense",
    )
    p = db.run(
        """INSERT INTO debt_payments(debt_id,amount_minor,status,created_at,submitted_by,payment_date)
         VALUES(?,?,'pending',?,?,?)""",
        d,
        n,
        now(),
        row.debtor,
        day,
    ).lastrowid
    notify(db, w, row.creditor, "payment.pending", p, d)
    db.audit("payment.submitted", w, p)
    return dict(id=p, **{"debt": view(debt(db, w, d))})


class Accept(Body):
    pass


class Reject(Body):
    reason: Reason


def decide(db, w, d, p, reason=None):
    row = debt(db, w, d)
    check(row.creditor == db.actor.id)
    payment = one(db, "SELECT * FROM debt_payments WHERE debt_id=? AND id=?", d, p)
    check(payment.status == "pending", 409, "already_decided")
    if reason is None:
        check(payment.amount_minor <= row.principal - row.paid, 409, "amount_changed")
    status = "rejected" if reason else "confirmed"
    db.run(
        "UPDATE debt_payments SET status=?,decided_at=?,decided_by=?,rejection_reason=? WHERE id=?",
        status,
        now(),
        db.actor.id,
        reason,
        p,
    )
    notify(db, w, row.debtor, "payment." + status, p, d)
    db.audit("payment." + status, w, p)
    current = debt(db, w, d)
    if current.principal == current.paid:
        db.run(
            "UPDATE debt_reminders SET status='cancelled',processed_at=? WHERE debt_id=? AND status='pending'",
            now(),
            d,
        )
    return dict(id=p, status=status, debt=view(current))


@router.post(base + "/{d}/payments/{p}/confirm", response_model=out.Decision)
@write(party=True)
def approve_payment(w: RecordId, d: RecordId, p: RecordId, data: Accept, db: DB, key: Key):
    return decide(db, w, d, p)


@router.post(base + "/{d}/payments/{p}/reject", response_model=out.Decision)
@write(party=True)
def reject_payment(w: RecordId, d: RecordId, p: RecordId, data: Reject, db: DB, key: Key):
    return decide(db, w, d, p, data.reason)


class Schedule(Body):
    due_at: Id | None = None


def dispatch(db, stamp):
    for r in db.rows(
        """SELECT r.*,d.debtor,d.creditor,d.principal,d.paid,w.closed_at,
       a.status sender_status,b.status receiver_status FROM debt_reminders r JOIN debt_totals d ON d.id=r.debt_id
       AND d.workspace_id=r.workspace_id JOIN workspaces w ON r.workspace_id=w.id
       JOIN memberships a ON d.creditor=a.id JOIN memberships b ON d.debtor=b.id
       WHERE r.status='pending' AND r.due_at<=? ORDER BY r.id""",
        stamp,
    ):
        eligible = (
            not r.closed_at
            and r.sender == r.creditor
            and r.principal > r.paid
            and r.sender_status == r.receiver_status == "active"
        )
        if eligible:
            notify(db, r.workspace_id, r.debtor, "debt.reminder", r.debt_id, r.id)
        state = "sent" if eligible else "cancelled"
        db.run("UPDATE debt_reminders SET status=?,processed_at=? WHERE id=?", state, stamp, r.id)
        db.run(
            """INSERT INTO audit_events(actor,action,workspace_id,target,created_at,source)
               SELECT user_id,?,?,?,?, 'system' FROM memberships WHERE id=?""",
            "reminder." + state,
            r.workspace_id,
            r.id,
            stamp,
            r.sender,
        )


def run_due(engine):
    with transaction(engine) as db:
        dispatch(db, now())


async def worker(engine, stop):
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=30)
        except TimeoutError:
            try:
                await asyncio.to_thread(run_due, engine)
            except OperationalError:
                continue


@router.post(base + "/{d}/reminders", response_model=out.Reminder)
@write(party=True)
def remind(w: RecordId, d: RecordId, data: Schedule, db: DB, key: Key):
    row = debt(db, w, d)
    check(row.creditor == db.actor.id)
    check(row.principal > row.paid, 409, "settled")
    check(
        db.one("SELECT 1 FROM memberships WHERE id=? AND status='active'", row.debtor),
        409,
        "inactive_member",
    )
    stamp = now()
    r = db.run(
        "INSERT INTO debt_reminders VALUES(NULL,?,?,?,?,'pending',?,NULL)",
        w,
        d,
        row.creditor,
        data.due_at or stamp,
        stamp,
    ).lastrowid
    db.audit("reminder.created", w, r)
    dispatch(db, stamp)
    return one(db, "SELECT id,status,due_at FROM debt_reminders WHERE id=?", r)


@router.get(base + "/{d}/reminders", response_model=list[out.Scheduled])
def reminders(w: RecordId, d: RecordId, db: DB):
    actor = membership(db, w)
    check(actor.id == debt(db, w, d).creditor)
    return db.rows(
        "SELECT id,due_at,status,processed_at FROM debt_reminders WHERE workspace_id=? AND debt_id=? AND sender=?",
        w,
        d,
        actor.id,
    )


@router.post(base + "/{d}/reminders/{r}/cancel", response_model=out.Status)
@write(party=True)
def cancel_reminder(w: RecordId, d: RecordId, r: RecordId, data: Accept, db: DB, key: Key):
    check(db.actor.id == debt(db, w, d).creditor)
    check(
        db.run(
            """UPDATE debt_reminders SET status='cancelled',processed_at=? WHERE id=? AND workspace_id=? AND debt_id=?
       AND sender=? AND status='pending'""",
            now(),
            r,
            w,
            d,
            db.actor.id,
        ).rowcount,
        409,
        "not_pending",
    )
    db.audit("reminder.cancelled", w, r)
    return dict(id=r, status="cancelled")


VISIBLE = """ FROM notifications n JOIN memberships m ON n.recipient=m.id JOIN workspaces w ON n.workspace_id=w.id
  WHERE m.user_id=? AND m.status='active' AND w.closed_at IS NULL AND (n.type!='debt.reminder' OR EXISTS(
    SELECT 1 FROM open_debts d JOIN memberships c ON d.creditor=c.id WHERE d.id=n.related_id
    AND d.debtor=m.id AND d.principal>d.paid AND c.status='active'))"""


@router.get("/notifications", response_model=list[out.Notification])
def inbox(db: DB):
    prefs = db.one("SELECT lock_screen FROM preferences WHERE user_id=?", db.uid)
    label = "Scope reminder" if prefs and prefs.lock_screen == "generic" else "Scope"
    return [
        dict(**r, lock_screen=label)
        for r in db.rows(
            "SELECT n.id,n.workspace_id,n.type,n.related_id,n.created_at,n.read_at"
            + VISIBLE
            + " ORDER BY n.id DESC",
            db.uid,
        )
    ]


@router.post("/notifications/{i}/read", response_model=out.Seen)
def mark_read(i: RecordId, db: DB):
    one(db, "SELECT n.id" + VISIBLE + " AND n.id=?", db.uid, i)
    db.run("UPDATE notifications SET read_at=COALESCE(read_at,?) WHERE id=?", now(), i)
    return dict(id=i, read=True)
