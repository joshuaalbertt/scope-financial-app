"""Exercise the actual 5H -> 5I upgrade with committed balances and an existing session."""

import secrets
from uuid import uuid4

from alembic.config import Config
from conftest import auth, identity, login
from fastapi.testclient import TestClient
from finance_cases import read, send
from test_transfers import movement
from test_workspaces import create, spaces

from alembic import command
from app.accounts import Identity, bootstrap
from app.common import transaction
from app.db import ROOT, migrate
from app.main import create_app


def test_preserve_history_on_upgrade(tmp_path):
    database = tmp_path / "upgrade.db"
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["path"] = database
    command.upgrade(config, "0009")
    key = secrets.token_bytes(32)
    profile = identity("migration-test")
    with TestClient(create_app(database, key)) as before:
        bootstrap(before.app.state.engine, Identity(**profile))
        h = auth(login(before, profile).json()["access_token"])
        source = create(before, h, "500000", kind="private").json()["id"]
        dest = create(before, h).json()["id"]
        intent = uuid4()
        body = movement(source, dest)
        posted = send(before, h, "/api/v1/transfers", body, status=201, key=intent)
        assert read(before, h, "/api/v1/health")["revision"] == "0009"
        with transaction(before.app.state.engine, False) as db:
            audit = db.rows("SELECT * FROM audit_events ORDER BY id")
    migrate(database)
    migrate(database)
    with TestClient(create_app(database, key)) as after:
        assert read(after, h, "/api/v1/health")["revision"] == "0010"
        assert send(after, h, "/api/v1/transfers", body, status=201, key=intent) == posted
        assert read(after, h, f"{spaces}/{source}/balances")["balance"] == "197500.00"
        assert read(after, h, f"{spaces}/{dest}/balances")["balance"] == "300000.00"
        with transaction(after.app.state.engine, False) as db:
            assert db.rows("SELECT * FROM audit_events ORDER BY id") == audit
            assert db.run("SELECT count(*) FROM audit_trail").scalar() == len(audit)
            assert db.run("SELECT count(*) FROM transfers").scalar() == 1
            assert db.run("PRAGMA integrity_check").scalar() == "ok"
            assert not db.one("PRAGMA foreign_key_check")
