"""Local, interactive instance initialization. Run from the backend directory."""

from argparse import ArgumentParser
from getpass import getpass

from fastapi import HTTPException
from pydantic import ValidationError

from .accounts import Identity, bootstrap, normalized
from .common import check, transaction, verify
from .db import database_path, engine_for


def main():
    parser = ArgumentParser()
    parser.add_argument("action", choices=["init", "promote"])
    action = parser.parse_args().action
    engine = engine_for(database_path())
    email = input("Admin email: ").strip()
    password = getpass("Password: ")
    try:
        if action == "init":
            if password != getpass("Repeat password: "):
                raise SystemExit("Passwords do not match.")
            data = Identity(
                email=email,
                password=password,
                display_name=input("Display name: "),
                username=input("Username: "),
            )
            result = bootstrap(engine, data)
            print("Save this recovery code privately. It appears once.")
            print(result["recovery_code"])
        else:
            target = normalized(input("Existing account to promote (email): ").strip())
            with transaction(engine) as db:
                actor = db.one(
                    "SELECT * FROM users WHERE email=? AND admin=1 AND deleted_at IS NULL",
                    normalized(email),
                )
                check(actor and verify(actor.password_hash, password))
                member = db.one("SELECT id FROM users WHERE email=? AND deleted_at IS NULL", target)
                check(member)
                db.uid = actor.id
                db.run("UPDATE users SET admin=1 WHERE id=?", member.id)
                db.audit("admin.promoted", target=member.id)
                print("Instance access updated.")
    except ValidationError:
        raise SystemExit(
            "Check email, username (3-40), display name and password (10-256 characters)."
        ) from None
    except HTTPException as exc:
        raise SystemExit(exc.detail) from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
