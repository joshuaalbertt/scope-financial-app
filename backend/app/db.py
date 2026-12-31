import os
from pathlib import Path

from alembic.config import Config
from sqlalchemy import URL, create_engine, event

from alembic import command

ROOT = Path(__file__).resolve().parents[1]


def database_path():
    return Path(os.environ.get("SCOPE_DATABASE", ROOT / "instance" / "scope.sqlite3")).resolve()


def engine_for(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        hide_parameters=True,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def connect(db, _):
        db.isolation_level = None
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        if db.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise RuntimeError("SQLite foreign keys required")
        if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise RuntimeError("SQLite WAL required")

    @event.listens_for(engine, "begin")
    def begin(conn):
        conn.exec_driver_sql(
            "BEGIN IMMEDIATE" if conn.get_execution_options().get("write", True) else "BEGIN"
        )

    return engine


def migrate(path):
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["path"] = path
    command.upgrade(cfg, "head")
