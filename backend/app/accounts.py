"""Account credentials are issued once. Only their digests enter SQLite."""

import unicodedata
from typing import Annotated

from fastapi import APIRouter, Request
from pydantic import EmailStr, Field, SecretStr, StrictBool, StringConstraints

from . import responses as out
from .common import (
    DB,
    Body,
    RecordId,
    check,
    digest,
    hasher,
    now,
    throttle,
    token,
    transaction,
    verify,
)
from .services.privacy import erase_personal

router = APIRouter()
Password = Annotated[SecretStr, Field(min_length=10, max_length=256)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[a-zA-Z0-9_.-]{3,40}$")
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class Login(Body):
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=256)


class Identity(Body):
    email: EmailStr
    username: Username
    display_name: Name
    password: Password


class Register(Identity):
    invitation_token: SecretStr = Field(min_length=1, max_length=128)


class Recover(Body):
    email: EmailStr
    recovery_code: SecretStr = Field(min_length=1, max_length=128)
    new_password: Password


class Confirm(Body):
    password: SecretStr = Field(min_length=1, max_length=256)


class Change(Confirm):
    new_password: Password


class Delete(Confirm):
    confirm: StrictBool


class Profile(Body):
    display_name: Name
    username: Username
    bio: str | None = Field(None, max_length=300)


def normalized(name):
    return unicodedata.normalize("NFKC", name).casefold()


def rotate(db, uid):
    secret = token()
    db.run(
        "UPDATE recovery_codes SET revoked_at=? WHERE user_id=? AND used_at IS NULL AND revoked_at IS NULL",
        now(),
        uid,
    )
    db.run(
        "INSERT INTO recovery_codes(digest,user_id,created_at) VALUES(?,?,?)",
        digest(secret),
        uid,
        now(),
    )
    return secret


def create_user(db, data, admin=False):
    uid = db.run(
        """INSERT INTO users(email,username,normalized_username,display_name,password_hash,admin,created_at)
        VALUES(?,?,?,?,?,?,?)""",
        normalized(data.email),
        data.username,
        normalized(data.username),
        data.display_name,
        hasher.hash(data.password.get_secret_value()),
        int(admin),
        now(),
    ).lastrowid
    db.uid = uid
    db.audit("account.created", target=uid)
    return {"id": uid, "recovery_code": rotate(db, uid)}


def bootstrap(engine, data):
    with transaction(engine) as db:
        check(not db.one("SELECT id FROM users LIMIT 1"), 409, "already_initialized")
        return create_user(db, data, admin=True)


def session(db):
    raw = token()
    start = now()
    expiry = start + 30 * 86400
    sid = db.run(
        """INSERT INTO sessions(user_id,digest,created_at,expires_at,last_seen_at)
        VALUES(?,?,?,?,?)""",
        db.uid,
        digest(raw),
        start,
        expiry,
        start,
    ).lastrowid
    db.audit("session.created", target=sid)
    return {"access_token": raw, "token_type": "bearer", "expires_at": expiry}


def revoke_all(db):
    db.run("UPDATE sessions SET revoked_at=? WHERE user_id=? AND revoked_at IS NULL", now(), db.uid)


@router.post("/admin/registration-invitations", response_model=out.Registration)
def issue_registration(db: DB):
    check(db.user.admin)
    raw = token()
    expiry = now() + 86400
    iid = db.run(
        "INSERT INTO registration_invitations(creator_id,digest,expires_at) VALUES(?,?,?)",
        db.uid,
        digest(raw),
        expiry,
    ).lastrowid
    db.audit("registration.issued", target=iid)
    return {"id": iid, "invitation_token": raw, "expires_at": expiry}


@router.post("/admin/registration-invitations/{iid}/revoke", response_model=out.Revoked)
def revoke_registration(iid: RecordId, db: DB):
    check(db.user.admin)
    check(
        db.run(
            "UPDATE registration_invitations SET revoked_at=? WHERE id=? AND redeemed_at IS NULL AND revoked_at IS NULL",
            now(),
            iid,
        ).rowcount,
        404,
        "not_found",
    )
    db.audit("registration.revoked", target=iid)
    return {"revoked": True}


@router.post("/auth/register", status_code=201, response_model=out.Registered)
def register(data: Register, request: Request):
    throttle(request, "register", normalized(data.email))
    with transaction(request.app.state.engine) as db:
        check(
            db.run(
                """UPDATE registration_invitations SET redeemed_at=? WHERE digest=?
            AND redeemed_at IS NULL AND revoked_at IS NULL AND expires_at>?
            AND creator_id IN (SELECT id FROM users WHERE admin=1 AND deleted_at IS NULL)""",
                now(),
                digest(data.invitation_token.get_secret_value()),
                now(),
            ).rowcount,
            400,
            "invalid_invitation",
        )
        return {**create_user(db, data), **session(db)}


@router.post("/auth/login", response_model=out.SessionToken)
def login(data: Login, request: Request):
    email = normalized(data.email)
    throttle(request, "login", email)
    with transaction(request.app.state.engine) as db:
        user = db.one(
            "SELECT id,password_hash FROM users WHERE email=? AND deleted_at IS NULL", email
        )
        check(
            verify(user.password_hash if user else None, data.password.get_secret_value()),
            401,
            "invalid_credentials",
        )
        db.uid = user.id
        return session(db)


@router.post("/auth/recover", response_model=out.Recovery)
def recover(data: Recover, request: Request):
    email = normalized(data.email)
    throttle(request, "recover", email)
    with transaction(request.app.state.engine) as db:
        user = db.one(
            """SELECT u.id FROM recovery_codes r JOIN users u ON u.id=r.user_id
            WHERE u.email=? AND u.deleted_at IS NULL AND r.digest=? AND r.revoked_at IS NULL AND r.used_at IS NULL""",
            email,
            digest(data.recovery_code.get_secret_value()),
        )
        check(user, 400, "invalid_recovery")
        db.uid = user.id
        db.run(
            "UPDATE recovery_codes SET used_at=? WHERE user_id=? AND used_at IS NULL AND revoked_at IS NULL",
            now(),
            db.uid,
        )
        db.run(
            "UPDATE users SET password_hash=? WHERE id=?",
            hasher.hash(data.new_password.get_secret_value()),
            db.uid,
        )
        revoke_all(db)
        db.audit("account.recovered")
        return {"recovery_code": rotate(db, db.uid)}


@router.post("/auth/recovery-code/rotate", response_model=out.Recovery)
def rotate_code(data: Confirm, db: DB):
    check(verify(db.user.password_hash, data.password.get_secret_value()))
    db.audit("recovery.rotated")
    return {"recovery_code": rotate(db, db.uid)}


@router.post("/auth/password", response_model=out.LoginRequired)
def password(data: Change, db: DB):
    check(verify(db.user.password_hash, data.password.get_secret_value()))
    db.run(
        "UPDATE users SET password_hash=? WHERE id=?",
        hasher.hash(data.new_password.get_secret_value()),
        db.uid,
    )
    revoke_all(db)
    db.audit("password.changed")
    return {"login_required": True}


@router.get("/auth/sessions", response_model=list[out.SessionInfo])
def sessions(db: DB):
    return db.rows(
        """SELECT id,created_at,last_seen_at,expires_at,id=? AS current_session FROM sessions
        WHERE user_id=? AND revoked_at IS NULL AND expires_at>? ORDER BY id DESC""",
        db.user.sid,
        db.uid,
        now(),
    )


@router.post("/auth/sessions/{sid}/revoke", response_model=out.Revoked)
def revoke_session(sid: RecordId, db: DB):
    check(
        db.run(
            "UPDATE sessions SET revoked_at=? WHERE id=? AND user_id=? AND revoked_at IS NULL",
            now(),
            sid,
            db.uid,
        ).rowcount,
        404,
        "not_found",
    )
    db.audit("session.revoked", target=sid)
    return {"revoked": True}


@router.post("/auth/logout", response_model=out.Revoked)
def logout(db: DB):
    return revoke_session(db.user.sid, db)


@router.get("/me", response_model=out.Profile)
def me(db: DB):
    return db.one("SELECT id,email,username,display_name,bio,admin FROM users WHERE id=?", db.uid)


@router.patch("/me", response_model=out.Profile)
def profile(data: Profile, db: DB):
    db.run(
        "UPDATE users SET display_name=?,username=?,normalized_username=?,bio=? WHERE id=?",
        data.display_name,
        data.username,
        normalized(data.username),
        data.bio,
        db.uid,
    )
    db.audit("profile.changed")
    return me(db)


@router.post("/me/delete", response_model=out.Deleted)
def remove_account(data: Delete, db: DB):
    check(data.confirm and verify(db.user.password_hash, data.password.get_secret_value()))
    if db.user.admin:
        check(
            db.one("SELECT id FROM users WHERE admin=1 AND deleted_at IS NULL AND id!=?", db.uid),
            409,
            "last_admin",
        )
    check(
        not db.one(
            """SELECT m.id FROM memberships m JOIN workspaces w ON m.workspace_id=w.id
        WHERE m.user_id=? AND m.role='owner' AND m.status='active'
        AND w.kind='shared' AND w.closed_at IS NULL""",
            db.uid,
        ),
        409,
        "transfer_or_close_first",
    )
    t = now()
    revoke_all(db)
    db.run("DELETE FROM avatars WHERE user_id=?", db.uid)
    db.run("DELETE FROM recovery_codes WHERE user_id=?", db.uid)
    db.run(
        "UPDATE registration_invitations SET revoked_at=? WHERE creator_id=? AND redeemed_at IS NULL",
        t,
        db.uid,
    )
    db.run(
        "UPDATE workspace_invitations SET revoked_at=? WHERE issuer IN (SELECT id FROM memberships WHERE user_id=?) AND redeemed_at IS NULL",
        t,
        db.uid,
    )
    db.run(
        "DELETE FROM membership_permissions WHERE membership_id IN (SELECT id FROM memberships WHERE user_id=?)",
        db.uid,
    )
    erase_personal(db)
    # Remove private opening data. Shared records retain the original membership key.
    private = "SELECT w.id FROM workspaces w JOIN memberships m ON m.workspace_id=w.id WHERE m.user_id=? AND w.kind='private'"
    db.run(f"DELETE FROM opening_shares WHERE workspace_id IN ({private})", db.uid)
    db.run(f"DELETE FROM opening_balances WHERE workspace_id IN ({private})", db.uid)
    db.run(
        f"UPDATE workspaces SET name='Deleted',closed_at=COALESCE(closed_at,?),version=version+1 WHERE id IN ({private})",
        t,
        db.uid,
    )
    db.run("DELETE FROM idempotency_records WHERE actor=?", db.uid)
    db.run(
        "UPDATE memberships SET status='revoked',closed_at=? WHERE user_id=? AND status='active'",
        t,
        db.uid,
    )
    db.run(
        """UPDATE users SET email=NULL,username=NULL,normalized_username=NULL,display_name='Deleted member',
       bio=NULL,password_hash=NULL,deleted_at=?,admin=0 WHERE id=?""",
        t,
        db.uid,
    )
    db.audit("account.deleted", target=db.uid)
    return {"deleted": True}
