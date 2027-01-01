"""Run only against disposable SQLite databases and freshly generated test keys."""

import hashlib
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from finance_cases import read, send
from test_debts import claim, setup
from test_transfers import movement
from test_workspaces import create
from test_workspaces import group as group

from app import backup
from app.backup import BackupError, BackupPlan, generate_key, restore
from app.common import transaction
from app.main import create_app


@pytest.fixture
def plan(client, tmp_path):
    folder = tmp_path / "archives"
    folder.mkdir()
    private = tmp_path / "keys"
    private.mkdir()
    key = private / "daily.key"
    generate_key(key)
    return BackupPlan(Path(client.app.state.engine.url.database), folder, key)


def fingerprint(database):
    # Compare every persisted row and the schema without dumping data in a failure.
    digest = hashlib.sha256()
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn:
        for row in conn.iterdump():
            digest.update(row.encode("utf8"))
    return digest.digest()


def test_online_restore_preserves_ledger_and_replay(client, group, plan, tmp_path):
    h, other, path, t, debt, _ = setup(client, group)
    payment = claim(client, other, debt)
    send(client, h, payment + "/confirm")
    send(client, h, t + "/refunds", dict(amount="50000", business_date="2025-02-14"), status=201)
    private = create(client, h, "500000", kind="private", name="FixturePersonal").json()["id"]
    key = uuid4()
    body = movement(private, group[2])
    transfer = send(client, h, "/api/v1/transfers", body, status=201, key=key)
    send(
        client,
        h,
        path + "/goals",
        dict(scope="shared", title="Trip", target="500000", initial_allocation="250000"),
        status=201,
    )
    suffixes = [
        "/balances",
        "/debts",
        "/transfers",
        "/transactions",
        "/goals",
        "/reports/annual?year=2025",
    ]
    expected = [read(client, h, path + x) for x in suffixes]
    assert expected[0]["balance"] == "300000.00" and expected[0]["unallocated"] == "50000.00"
    assert expected[1]["items"][0]["outstanding"] == "25000.00"
    assert Path(str(plan.database) + "-wal").stat().st_size > 0
    before = fingerprint(plan.database)
    with transaction(client.app.state.engine) as writer:
        writer.run("INSERT INTO attempts VALUES('not-yet-committed',1,42)")
        archive = plan.run(date(2026, 1, 1))
    assert fingerprint(plan.database) != before
    assert b"SQLite format" not in archive.read_bytes()
    assert b"FixturePersonal" not in archive.read_bytes()
    recovered = restore(archive, plan.key_file, tmp_path / "separate")
    assert fingerprint(recovered) == before
    with TestClient(create_app(recovered, client.app.state.key)) as restored:
        assert [read(restored, h, path + x) for x in suffixes] == expected
        assert send(restored, h, "/api/v1/transfers", body, status=201, key=key) == transfer
        assert read(restored, h, path + "/balances") == expected[0]
        with transaction(restored.app.state.engine, False) as db:
            assert db.run("SELECT count(*) FROM transfers").scalar() == 1
            assert not db.one("SELECT 1 FROM attempts WHERE bucket='not-yet-committed'")


def test_wrong_key_tamper_and_existing_targets(plan, tmp_path):
    archive = plan.run(date(2026, 1, 1))
    wrong = plan.key_file.with_name("other.key")
    generate_key(wrong)
    with pytest.raises(FileExistsError):
        generate_key(plan.key_file)
    dest = tmp_path / "new"
    with pytest.raises(InvalidTag):
        restore(archive, wrong, dest)
    with pytest.raises(FileExistsError):
        restore(archive, plan.key_file, plan.database.parent)
    with pytest.raises(BackupError):
        restore(archive, plan.key_file, plan.directory / "unsafe")
    raw = archive.read_bytes()
    mislabeled = archive.with_name("scope-2026-01-02.scopebak")
    mislabeled.write_bytes(raw)
    with pytest.raises(InvalidTag):
        restore(mislabeled, plan.key_file, dest)
    archive.write_bytes(raw[:-1])
    with pytest.raises(InvalidTag):
        restore(archive, plan.key_file, dest)
    assert not dest.exists()
    # A bad day does not prevent the next scheduled backup or erase good history.
    next_archive = plan.run(date(2026, 1, 3))
    assert restore(next_archive, plan.key_file, dest).is_file()
    assert archive.read_bytes() == raw[:-1]


def test_rotation_restart_and_safe_failure(plan, monkeypatch, caplog):
    start = date(2026, 1, 1)
    sentinel = plan.directory / "operator-note.txt"
    sentinel.write_text("leave alone")
    days = [start + timedelta(days=i) for i in range(8)]
    files = [plan.run(day) for day in days[:7]]
    assert len(list(plan.directory.glob("*.scopebak"))) == 7
    before = files[-1].read_bytes()
    assert plan.run(days[6]).read_bytes() == before

    def full(*args):
        raise OSError("sensitive path must not appear in logs")

    with monkeypatch.context() as m:
        m.setattr(backup, "publish_once", full)
        assert not plan.attempt(days[7])
    assert "Daily backup failed" in caplog.text and "sensitive path" not in caplog.text
    assert not list(plan.directory.glob("*.tmp"))
    assert all(x.exists() for x in files)
    assert plan.attempt(days[7])
    assert not files[0].exists() and all(x.exists() for x in files[1:])
    assert len(list(plan.directory.glob("*.scopebak"))) == 7
    assert sentinel.read_text() == "leave alone"


def test_backup_worker_on_start_and_restart(client, plan, monkeypatch):
    monkeypatch.setenv("SCOPE_BACKUP_DIR", str(plan.directory))
    with pytest.raises(BackupError):
        BackupPlan.configured(plan.database)
    monkeypatch.setenv("SCOPE_BACKUP_KEY_FILE", str(plan.key_file))
    day = date(2026, 1, 1)
    monkeypatch.setattr(backup, "archive_day", lambda: day)
    for attempt in range(2):
        with TestClient(create_app(plan.database, client.app.state.key)) as live:
            assert live.get("/api/v1/health").status_code == 200
        paths = list(plan.directory.glob("*.scopebak"))
        assert len(paths) == 1
        if attempt == 0:
            previous = paths[0].read_bytes()
        else:
            assert paths[0].read_bytes() == previous
    day += timedelta(days=1)
    with TestClient(create_app(plan.database, client.app.state.key)) as live:
        assert live.get("/api/v1/health").status_code == 200
    assert len(list(plan.directory.glob("*.scopebak"))) == 2


def test_unsafe_locations_and_invalid_ledger(client, plan, admin, tmp_path):
    with pytest.raises(BackupError):
        generate_key(backup.ROOT / "unsafe.key")
    with pytest.raises(BackupError):
        BackupPlan(plan.database, plan.database.parent, plan.key_file).run(date.today())
    with pytest.raises(BackupError):
        BackupPlan(plan.database, plan.key_file.parent, plan.key_file).run(date.today())
    create(client, admin[1], "10")
    with transaction(client.app.state.engine) as db:
        db.run("UPDATE opening_balances SET amount_minor=amount_minor+1")
    with pytest.raises(BackupError, match="Ownership"):
        plan.run(date.today())
    assert not list(plan.directory.iterdir())


def test_two_schedulers_publish_once(plan, monkeypatch):
    sync = Barrier(2, timeout=10)
    publish_once = backup.publish_once

    def race(staging, path):
        sync.wait()
        publish_once(staging, path)

    monkeypatch.setattr(backup, "publish_once", race)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(plan.run, [date(2026, 1, 1)] * 2)
    assert a == b and list(plan.directory.iterdir()) == [a]


def test_operator_commands(plan, tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["app.backup", *map(str, args)])
        backup.main()

    key = plan.key_file.with_name("operator.key")
    monkeypatch.setenv("SCOPE_DATABASE", str(plan.database))
    monkeypatch.setenv("SCOPE_BACKUP_DIR", str(plan.directory))
    monkeypatch.setenv("SCOPE_BACKUP_KEY_FILE", str(key))
    run("keygen", "--output", key)
    run("create")
    (archive,) = plan.directory.glob("*.scopebak")
    dest = tmp_path / "restore"
    run("restore", "--archive", archive, "--key-file", key, "--into", dest)
    assert fingerprint(dest / "scope.sqlite3") == fingerprint(plan.database)
    with pytest.raises(SystemExit) as error:
        run("restore", "--archive", archive, "--key-file", key, "--into", dest)
    assert error.value.code == 1
    out, err = capsys.readouterr()
    assert str(key) not in out + err and "verified" in out and "failed" in err
