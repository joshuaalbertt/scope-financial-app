from typing import Literal

from fastapi import APIRouter

from . import responses as out
from .common import DB, Body, RecordId, check, now
from .domain.amounts import Id, bounded, positive
from .services.finance import Day, Key, actual, write
from .services.ledger import category_for, post
from .workspaces import (
    Money,
    membership,
    minor,
    money,
    permissions,
    require_permission,
)
from .workspaces import Permission as P

router = APIRouter()


class Movement(Body):
    source: Id
    destination: Id
    principal: Money
    fee: Money = "0"
    fee_category_id: Id | None = None
    business_date: Day


class Completed(Movement):
    confirm: Literal[True]


def validate(db, data):
    check(data.source != data.destination, 422, "same_workspace")
    a, b = [require_permission(db, w, P.CREATE) for w in (data.source, data.destination)]
    check(a.currency == b.currency, 422, "currency_mismatch")
    for actor in (a, b):
        actual(actor, data.business_date)
    n, fee = positive(data.principal), minor(data.fee)
    bounded(n + fee)
    if data.fee_category_id:
        check(fee > 0, 422, "unexpected_fee_category")
        category_for(db, data.source, data.fee_category_id, "expense")
    return a, b, n, fee


@router.get("/workspaces/{w}/transfer-destinations", response_model=list[out.Destination])
def destinations(w: RecordId, db: DB):
    source = require_permission(db, w, P.CREATE)
    result = []
    for x in db.rows(
        """SELECT w.id,w.name,w.currency FROM workspaces w JOIN memberships m ON w.id=m.workspace_id
    WHERE m.user_id=? AND m.status='active' AND w.closed_at IS NULL AND w.id!=? AND w.currency=? ORDER BY w.id""",
        db.uid,
        w,
        source.currency,
    ):
        if P.CREATE in permissions(db, membership(db, x.id)):
            result.append(x)
    return result


@router.post("/transfers/preview", response_model=out.TransferPreview)
def preview_transfer(data: Movement, db: DB):
    a, b, n, fee = validate(db, data)
    return dict(
        source=a.name,
        destination=b.name,
        currency=a.currency,
        business_date=data.business_date,
        principal=money(n),
        fee=money(fee),
        total_outflow=money(n + fee),
    )


@router.post("/transfers", status_code=201, response_model=out.Transfer)
@write(P.CREATE, both=True)
def transfer(data: Completed, db: DB, key: Key):
    a, b, n, fee = validate(db, data)
    day = data.business_date
    out = post(db, data.source, a, "transfer_out", day, n, -n, {a.id: (-n, 0, 0)})
    incoming = post(db, data.destination, b, "transfer_in", day, n, n, {b.id: (n, 0, 0)})
    charge = (
        post(
            db,
            data.source,
            a,
            "transfer_fee",
            day,
            fee,
            -fee,
            {a.id: (-fee, fee, 0)},
            category=data.fee_category_id,
        )
        if fee
        else None
    )
    i = db.run(
        "INSERT INTO transfers VALUES(NULL,?,?,?,?,?,?,?)",
        db.uid,
        out["id"],
        incoming["id"],
        charge["id"] if charge else None,
        n,
        a.currency,
        now(),
    ).lastrowid
    for w in (data.source, data.destination):
        db.audit("transfer.completed", w, i)
    return dict(id=i, source=out, destination=incoming, fee=charge, total_outflow=money(n + fee))


def visible_transfers(db, w, start="0001-01-01", end="9999-12-31", member=None):
    membership(db, w)
    result = []
    for r in db.rows(
        """SELECT x.*,t.id leg,t.business_date,t.creator_membership_id,t.kind
      FROM transfers x JOIN transactions t ON t.id IN (x.source_tx,x.destination_tx)
      WHERE t.workspace_id=? AND t.business_date BETWEEN ? AND ? AND (? IS NULL OR t.creator_membership_id=?)
      ORDER BY t.business_date DESC,t.id DESC""",
        w,
        start,
        end,
        member,
        member,
    ):
        outgoing = r.source_tx == r.leg
        other = db.one(
            """SELECT w.id,w.name,t.id tx FROM transactions t JOIN workspaces w ON w.id=t.workspace_id
         JOIN memberships m ON m.workspace_id=w.id WHERE t.id=? AND w.closed_at IS NULL AND m.status='active' AND m.user_id=?""",
            r.destination_tx if outgoing else r.source_tx,
            db.uid,
        )
        item = dict(
            transaction_id=r.leg,
            business_date=r.business_date,
            kind=r.kind,
            principal=money(r.principal),
            currency=r.currency,
        )
        if other:
            item.update(other_workspace=other.id, other_name=other.name, other_transaction=other.tx)
        if outgoing and r.fee_tx:
            item["fee_transaction"] = r.fee_tx
        result.append(item)
    return result


@router.get("/workspaces/{w}/transfers", response_model=list[out.VisibleTransfer])
def transfers(w: RecordId, db: DB):
    return visible_transfers(db, w)
