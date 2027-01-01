"""Concurrent HTTP calls share the database, not a SQLAlchemy connection."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from finance_cases import draft, prepare, read, send
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from test_debts import setup
from test_transfers import movement
from test_workspaces import create, spaces
from test_workspaces import group as group

from app import ledger
from app.common import transaction


def race(client, headers, requests):
    ready = Barrier(len(requests), timeout=10)

    def submit(item):
        path, body, key = item
        ready.wait()
        return client.post(path, json=body, headers={**headers, "Idempotency-Key": str(key)})

    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        return list(pool.map(submit, requests))


def test_same_key_one_fee_and_append_only_audit(client, admin):
    h = admin[1]
    source = create(client, h, "500000", kind="private").json()
    dest = create(client, h).json()
    body = movement(source["id"], dest["id"])
    key = uuid4()
    path = "/api/v1/transfers"
    results = race(client, h, [(path, body, key)] * 4)
    assert all(x.status_code == 201 for x in results)
    assert all(x.json() == results[0].json() for x in results)
    assert (
        send(client, h, path, dict(body, fee="50"), key=key, status=409)["code"] == "key_conflict"
    )
    assert read(client, h, f"{spaces}/{source['id']}")["balance"] == "197500.00"
    assert read(client, h, f"{spaces}/{dest['id']}")["balance"] == "300000.00"
    engine = client.app.state.engine
    with transaction(engine, False) as db:
        assert db.run("SELECT count(*) FROM receipts WHERE operation='transfer'").scalar() == 1
        assert db.run("SELECT count(*) FROM transactions").scalar() == 3
        assert db.run("SELECT count(*) FROM transaction_revisions").scalar() == 3
        events = db.rows("SELECT * FROM audit_trail WHERE action='transfer.completed' ORDER BY id")
        assert len(events) == 2
        for row, w in zip(events, [source, dest], strict=True):
            assert row.actor_membership_id == w["membership_id"] and row.workspace_id == w["id"]
            assert row.entity_type == "transfer" and row.entity_id == results[0].json()["id"]
            assert row.created_at > 0 and row.source == "manual"
        assert (
            db.run("SELECT count(*) FROM audit_events WHERE action='transaction.created'").scalar()
            == 3
        )
        fields = {x.name for x in db.rows("PRAGMA table_info(audit_events)")}
        assert fields == {"id", "actor", "action", "workspace_id", "target", "created_at", "source"}
    for sql in (
        "UPDATE audit_events SET action='other' WHERE id=?",
        "DELETE FROM audit_events WHERE id=?",
        "INSERT OR REPLACE INTO audit_events SELECT * FROM audit_events WHERE id=?",
    ):
        with pytest.raises(IntegrityError), transaction(engine) as db:
            db.run(sql, events[0].id)
    with transaction(engine, False) as db:
        assert (
            db.rows("SELECT * FROM audit_trail WHERE action='transfer.completed' ORDER BY id")
            == events
        )


def test_invalid_response_rolls_back_before_retry(client, group, monkeypatch, caplog):
    h, _, path, _, _, category = prepare(client, group)
    key = uuid4()
    save = ledger.save

    def invalid(*args):
        result = save(*args)
        return dict(result, unexpected="internal-only-synthetic-field")

    url = path + "/transactions"
    payload = draft(category, "12")
    with monkeypatch.context() as m:
        m.setattr(ledger, "save", invalid)
        result = send(client, h, url, payload, key=key, status=500)
    assert result["code"] == "invalid_response"
    assert "internal-only-synthetic-field" not in str(result) + caplog.text
    with transaction(client.app.state.engine, False) as db:
        assert not db.one("SELECT id FROM transactions")
        assert not db.one("SELECT id FROM audit_events WHERE action='transaction.created'")
        assert not db.one("SELECT actor FROM receipts WHERE request_key=?", str(key))
    send(client, h, url, payload, key=key, status=201)
    assert read(client, h, path + "/balances")["balance"] == "-12.00"


def test_two_goals_share_one_balance(client, admin):
    h = admin[1]
    w = create(client, h, "100").json()["id"]
    path = f"{spaces}/{w}"
    requests = []
    for title in ("Travel", "Tuition"):
        item = send(
            client,
            h,
            path + "/goals",
            dict(title=title, target="100", scope="personal"),
            status=201,
        )
        requests.append(
            (f"{path}/goals/{item['id']}/contributions", dict(version=1, amount="75"), uuid4())
        )
    responses = race(client, h, requests)
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert (
        next(r for r in responses if r.status_code == 409).json()["code"]
        == "insufficient_available"
    )
    state = read(client, h, path + "/balances")
    assert (state["balance"], state["allocated"], state["unallocated"]) == (
        "100.00",
        "75.00",
        "25.00",
    )
    with transaction(client.app.state.engine, False) as db:
        assert db.run("SELECT count(*) FROM goal_contributions").scalar() == 1
        assert db.run("SELECT count(*) FROM receipts WHERE operation='allocate'").scalar() == 1
        assert db.run("SELECT count(*) FROM audit_events WHERE action LIKE 'goal.%'").scalar() == 3


def test_busy_database_is_retryable_and_reader_survives(client, admin):
    h = admin[1]
    engine = client.app.state.engine
    key = uuid4()

    def short_timeout(conn, *_):
        conn.execute("PRAGMA busy_timeout=50")

    event.listen(engine, "checkout", short_timeout)
    try:
        with transaction(engine) as db:
            assert db.run("PRAGMA journal_mode").scalar() == "wal"
            assert client.get("/api/v1/health").status_code == 200
            result = create(client, h, "10", key)
            assert result.status_code == 503 and result.json()["code"] == "storage_unavailable"
            assert int(result.headers["retry-after"]) > 0
            for table in ("workspaces", "idempotency_records"):
                assert db.run(f"SELECT count(*) FROM {table}").scalar() == 0
            assert not db.one("SELECT id FROM audit_events WHERE action='workspace.created'")
    finally:
        event.remove(engine, "checkout", short_timeout)
    first = create(client, h, "10", key)
    assert first.status_code == 201
    assert create(client, h, "10", key).json() == first.json()
    assert len(read(client, h, spaces)) == 1


def test_system_dispatch_keeps_origin_and_hides_content(client, group):
    h, _, _, _, debt, _ = setup(client, group)
    item = send(client, h, debt + "/reminders")
    with transaction(client.app.state.engine, False) as db:
        events = db.rows(
            "SELECT * FROM audit_trail WHERE entity_type='reminder' AND entity_id=? ORDER BY id",
            item["id"],
        )
        assert [(x.action, x.source) for x in events] == [
            ("reminder.created", "manual"),
            ("reminder.sent", "system"),
        ]
        assert events[0].actor_membership_id == events[1].actor_membership_id
        assert events[0].actor_user_id == events[1].actor_user_id
        assert events[1].workspace_id == group[2]
