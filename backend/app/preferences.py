import json
from typing import Literal

from fastapi import APIRouter

from .common import DB, Body, RecordId, check
from .planning import Month, Year
from .services.finance import today
from .workspaces import membership

router = APIRouter()


class Preferences(Body):
    language: Literal["en", "id"] = "en"
    theme: Literal["system", "light", "dark"] = "system"
    lock_screen: Literal["app_only", "generic"] = "app_only"
    home_order: list[
        Literal["budget_left", "balances", "goals", "recent", "debts", "income", "expenses"]
    ] = ["budget_left"]


@router.get("/me/preferences", response_model=Preferences)
def preferences(db: DB):
    row = db.one("SELECT * FROM preferences WHERE user_id=?", db.uid)
    if not row:
        return Preferences().model_dump()
    return dict(
        language=row.language,
        theme=row.theme,
        lock_screen=row.lock_screen,
        home_order=json.loads(row.home_order),
    )


@router.put("/me/preferences", response_model=Preferences)
def save_preferences(data: Preferences, db: DB):
    check(
        "budget_left" in data.home_order and len(data.home_order) == len(set(data.home_order)),
        422,
        "invalid_home_order",
    )
    db.run(
        "INSERT OR REPLACE INTO preferences VALUES(?,?,?,?,?)",
        db.uid,
        data.language,
        data.theme,
        data.lock_screen,
        json.dumps(data.home_order),
    )
    db.audit("preferences.changed")
    return preferences(db)


class Period(Body):
    year: Year
    month: Month | None = None


@router.get("/workspaces/{w}/period", response_model=Period)
def get_period(w: RecordId, db: DB):
    day = today(membership(db, w))
    return db.one(
        "SELECT year,month FROM report_periods WHERE workspace_id=? AND user_id=?", w, db.uid
    ) or dict(year=int(day[:4]), month=int(day[5:7]))


@router.put("/workspaces/{w}/period", response_model=Period)
def set_period(w: RecordId, data: Period, db: DB):
    membership(db, w)
    db.run(
        "INSERT OR REPLACE INTO report_periods VALUES(?,?,?,?)", w, db.uid, data.year, data.month
    )
    db.audit("period.selected", w)
    return data
