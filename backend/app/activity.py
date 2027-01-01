from fastapi import APIRouter, Query

from . import responses as out
from .common import DB, RecordId, check
from .services.finance import Day, valid_day
from .services.ledger import snapshot
from .workspaces import membership

router = APIRouter(prefix="/workspaces/{w}")


@router.get("/transactions", response_model=out.History)
def history(
    w: RecordId,
    db: DB,
    q: str | None = Query(None, max_length=120),
    kind: str | None = Query(None, max_length=48),
    start: Day | None = None,
    end: Day | None = None,
    category: int | None = Query(None, gt=0, le=2**63 - 1),
    member: int | None = Query(None, gt=0, le=2**63 - 1),
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = Query(None, max_length=30, pattern=r"^\d{4}-\d\d-\d\d:[0-9]{1,19}$"),
):
    membership(db, w)
    params = [w]
    where = ["t.workspace_id=?"]
    if q and q.strip():
        where.append("""(instr(lower(coalesce(t.description,'')),lower(?))>0 OR EXISTS
            (SELECT 1 FROM categories c WHERE c.id=t.category_id AND instr(lower(c.name),lower(?))>0))""")
        params.extend([q.strip(), q.strip()])
    if kind:
        where.append("kind=?")
        params.append(kind)
    if start:
        where.append("business_date>=?")
        params.append(valid_day(start))
    if end:
        where.append("business_date<=?")
        params.append(valid_day(end))
    check(not (start and end) or start <= end, 422, "invalid_range")
    if category:
        where.append("category_id=?")
        params.append(category)
    if member:
        where.append(
            "EXISTS(SELECT 1 FROM transaction_allocations WHERE transaction_id=t.id AND membership_id=?)"
        )
        params.append(member)
    if cursor:
        stamp, i = cursor.split(":")
        check(int(i) < 2**63, 422, "invalid_cursor")
        where.append("(business_date,id)<(?,?)")
        params.extend([valid_day(stamp), int(i)])
    rows = db.rows(
        "SELECT id,business_date FROM transactions t WHERE "
        + " AND ".join(where)
        + " ORDER BY business_date DESC,id DESC LIMIT ?",
        *params,
        limit + 1,
    )
    nxt = f"{rows[limit - 1].business_date}:{rows[limit - 1].id}" if len(rows) > limit else None
    return dict(items=[snapshot(db, w, row.id) for row in rows[:limit]], next_cursor=nxt)
