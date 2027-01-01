"""Local operator tools for encrypted, daily SQLite snapshots. No HTTP restore endpoint."""

import argparse
import asyncio
import logging
import os
import re
import sqlite3
import tempfile
import time
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .db import ROOT, database_path

LOG = logging.getLogger("uvicorn.error.scope.backup")
MAGIC = b"ScopeBackup\x01"
NAME = re.compile(r"scope-(\d{4}-\d{2}-\d{2})\.scopebak")
KEEP = 7


class BackupError(Exception):
    """No sensitive values should reach operator logs."""


def external(path: Path) -> Path:
    if not path.is_absolute() or path.is_symlink():
        raise BackupError("Use an absolute path without symlinks")
    path = path.resolve()
    if path.is_relative_to(ROOT.parent) or any(
        (p / ".git").exists() for p in (path, *path.parents)
    ):
        raise BackupError("Keep backup files and keys outside source control")
    return path


def generate_key(path: Path):
    path = external(path)
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as file:
        file.write(AESGCM.generate_key(bit_length=256))
        file.flush()
        os.fsync(file.fileno())


def cipher_for(path: Path, directory: Path):
    path = external(path)
    if path.is_relative_to(directory) or not path.is_file() or path.stat().st_size != 32:
        raise BackupError("Use a separate 32-byte key file")
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise BackupError("Key file permissions must be private")
    return AESGCM(path.read_bytes())


def verify(conn: sqlite3.Connection):
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise BackupError("Database integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise BackupError("Foreign key check failed")
    if len(conn.execute("SELECT version_num FROM alembic_version").fetchall()) != 1:
        raise BackupError("Missing schema version")
    # The source of truth remains the original ledger, including retained memberships.
    mismatch = conn.execute("""
        SELECT 1 FROM opening_balances b
        WHERE b.amount_minor + coalesce((
            SELECT sum(cash_minor) FROM transactions
            WHERE workspace_id=b.workspace_id AND status='active'),0)
        != (SELECT sum(balance) FROM member_totals WHERE workspace_id=b.workspace_id)
        LIMIT 1
    """).fetchone()
    if mismatch:
        raise BackupError("Ownership reconciliation failed")


def snapshot(database: Path) -> bytes:
    deadline = time.monotonic() + 120

    def check_time(*_):
        if time.monotonic() > deadline:
            raise BackupError("Snapshot timed out")

    # Keep the online backup in RAM. Opening the source read-only still includes the live WAL.
    with closing(sqlite3.connect(":memory:")) as copy:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as source:
            source.backup(copy, pages=256, progress=check_time, sleep=0.05)
        verify(copy)
        return copy.serialize()


def read_archive(file: Path, cipher: AESGCM) -> bytes:
    if file.is_symlink() or not NAME.fullmatch(file.name):
        raise BackupError("Unexpected archive")
    raw = file.read_bytes()
    if len(raw) < len(MAGIC) + 12 + 16 or not raw.startswith(MAGIC):
        raise BackupError("Unknown archive format")
    start = len(MAGIC)
    nonce = raw[start : start + 12]
    return cipher.decrypt(nonce, raw[start + 12 :], MAGIC + file.name.encode("ascii"))


def publish(file: Path, plaintext: bytes, cipher: AESGCM):
    nonce = os.urandom(12)
    encrypted = cipher.encrypt(nonce, plaintext, MAGIC + file.name.encode("ascii"))
    fd, staging = tempfile.mkstemp(dir=file.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as tmp:
            tmp.write(MAGIC + nonce + encrypted)
            tmp.flush()
            os.fsync(tmp.fileno())
        publish_once(staging, file)
    finally:
        Path(staging).unlink(missing_ok=True)


def publish_once(staging: str, file: Path):
    # Neither operation overwrites an existing target. POSIX rename would replace it.
    if os.name == "nt":
        os.rename(staging, file)
    else:
        os.link(staging, file)
        directory = os.open(file.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)


def archive_day():
    return datetime.now(UTC).date()


@dataclass(frozen=True)
class BackupPlan:
    database: Path
    directory: Path
    key_file: Path

    @classmethod
    def configured(cls, database: Path):
        directory = os.getenv("SCOPE_BACKUP_DIR")
        key = os.getenv("SCOPE_BACKUP_KEY_FILE")
        if not directory and not key:
            return None
        if not directory or not key:
            raise BackupError("Configure both backup directory and key file")
        return cls(database.resolve(), Path(directory), Path(key))

    def run(self, day: date) -> Path:
        directory = external(self.directory)
        database = self.database.resolve()
        if (
            not directory.is_dir()
            or directory.is_relative_to(database.parent)
            or database.is_relative_to(directory)
            or self.key_file.resolve().is_relative_to(database.parent)
        ):
            raise BackupError("Use a dedicated backup directory and separate key storage")
        cipher = cipher_for(self.key_file, directory)
        target = directory / f"scope-{day.isoformat()}.scopebak"
        previous = sorted(p for p in directory.iterdir() if NAME.fullmatch(p.name) and p < target)
        if not target.exists():
            try:
                publish(target, snapshot(database), cipher)
            except FileExistsError:
                pass  # A second worker won. Authenticate its archive before pruning.
        read_archive(target, cipher)
        if len(previous) >= KEEP:
            # Count only recoverable archives under this key, even after a damaged day.
            retained = 1
            for earlier in reversed(previous):
                try:
                    read_archive(earlier, cipher)
                except (BackupError, InvalidTag, FileNotFoundError):
                    LOG.warning("Unverified older backup skipped during retention")
                    continue
                if retained < KEEP:
                    retained += 1
                else:
                    earlier.unlink(missing_ok=True)
        return target

    def attempt(self, day: date) -> bool:
        try:
            self.run(day)
        except Exception:
            LOG.error(
                "Daily backup failed for %s UTC. Check storage, key and database integrity.", day
            )
            return False
        LOG.info("Daily backup verified for %s UTC", day)
        return True

    async def worker(self, stop: asyncio.Event):
        completed = None
        while not stop.is_set():
            day = archive_day()
            if day != completed and await asyncio.to_thread(self.attempt, day):
                completed = day
            try:
                await asyncio.wait_for(stop.wait(), timeout=300)
            except TimeoutError:
                pass


def restore(archive: Path, key: Path, into: Path) -> Path:
    """Restore only to a new, private directory. Never migrate, serve or replace a live DB."""
    archive = external(archive)
    into = external(into)
    if into.is_relative_to(archive.parent) or into.is_relative_to(key.resolve().parent):
        raise BackupError("Choose a separate restore directory")
    data = read_archive(archive, cipher_for(key, archive.parent))
    into.mkdir(mode=0o700, exist_ok=False)
    dest = into / "scope.sqlite3"
    handle = dest.open("xb")
    try:
        with handle as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        # The authenticated file is a standalone SQLite Online Backup with no WAL sidecar.
        with closing(sqlite3.connect(dest.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            verify(db)
    except Exception:
        dest.unlink(missing_ok=True)
        into.rmdir()
        raise
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("keygen").add_argument("--output", type=Path, required=True)
    commands.add_parser("create")
    recovery = commands.add_parser("restore")
    recovery.add_argument("--archive", type=Path, required=True)
    recovery.add_argument("--key-file", type=Path, required=True)
    recovery.add_argument("--into", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "keygen":
            generate_key(args.output)
            print("Private key created. Secure a separate recovery copy.")
        elif args.action == "create":
            plan = BackupPlan.configured(database_path())
            if not plan:
                raise BackupError("Missing backup settings")
            day = archive_day()
            plan.run(day)
            print(f"Daily backup verified for {day} UTC.")
        else:
            restore(args.archive, args.key_file, args.into)
            print("Isolated restore verified. Compare the ledger before any cutover.")
    except Exception:
        parser.exit(1, "Backup operation failed. Check paths, permissions, key and integrity.\n")


if __name__ == "__main__":
    main()
