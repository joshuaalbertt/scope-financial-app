import secrets

from fastapi.testclient import TestClient

from app.common import transaction
from app.db import migrate
from app.main import create_app


def test_upgrade_and_restart(tmp_path):
    path = tmp_path / "test.db"
    key = secrets.token_bytes(32)
    for attempt in range(2):
        migrate(path)
        with TestClient(create_app(path, key)) as client:
            assert client.get("/api/v1/health").json() == {
                "status": "ok",
                "revision": "0003",
            }
            with transaction(client.app.state.engine) as db:
                assert db.run("PRAGMA foreign_keys").scalar() == 1
                assert db.run("PRAGMA journal_mode").scalar() == "wal"
                if not attempt:
                    db.run("INSERT INTO attempts VALUES('synthetic',1,42)")
                assert db.one("SELECT count FROM attempts WHERE bucket='synthetic'")["count"] == 1
    second = tmp_path / "other.db"
    migrate(second)
    with TestClient(create_app(second, key)) as client:
        with transaction(client.app.state.engine) as db:
            assert db.one("SELECT count FROM attempts") is None
