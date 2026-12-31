import secrets

import pytest
from conftest import auth, identity, login, register
from fastapi import HTTPException

from app.accounts import Identity, bootstrap
from app.common import transaction

base = "/api/v1"


def test_private_registration(client, admin):
    _, root, _ = admin
    with pytest.raises(HTTPException):
        bootstrap(client.app.state.engine, Identity(**identity("second")))
    info, h, code = register(client, root, "alex")
    assert client.post(base + "/auth/register", json=info).status_code == 400
    assert client.post(base + "/admin/registration-invitations", headers=h).status_code == 403
    inv = client.post(base + "/admin/registration-invitations", headers=root).json()
    new = dict(**identity("other"), invitation_token=inv["invitation_token"])
    new["username"] = "ALEX"
    assert client.post(base + "/auth/register", json=new).status_code == 409
    assert client.post(
        base + "/admin/registration-invitations/%s/revoke" % inv["id"], headers=root
    ).is_success
    new["username"] = "different"
    assert client.post(base + "/auth/register", json=new).status_code == 400
    bad = client.post(base + "/auth/register", json=dict(**info, admin=True))
    assert bad.status_code == 422 and info["password"] not in bad.text
    assert bad.json()["request_id"] == bad.headers["x-request-id"]
    with transaction(client.app.state.engine, False) as db:
        for table, secret in [
            ("users", info["password"]),
            ("registration_invitations", info["invitation_token"]),
            ("sessions", h["Authorization"][7:]),
            ("recovery_codes", code),
        ]:
            assert secret not in str(db.rows("SELECT * FROM " + table))


def test_sessions_and_recovery(client, admin):
    data, h, code = admin
    second = auth(login(client, data).json()["access_token"])
    sessions = client.get(base + "/auth/sessions", headers=h).json()
    assert len(sessions) == 2
    sid = next(s["id"] for s in sessions if not s["current_session"])
    assert client.post(base + f"/auth/sessions/{sid}/revoke", headers=h).is_success
    assert client.get(base + "/me", headers=second).status_code == 401
    other = auth(login(client, data).json()["access_token"])
    payload = dict(email=data["email"], recovery_code=code, new_password=secrets.token_urlsafe())
    response = client.post(base + "/auth/recover", json=payload)
    assert response.json()["recovery_code"] != code
    assert client.post(base + "/auth/recover", json=payload).status_code == 400
    for old in [h, other]:
        assert client.get(base + "/me", headers=old).status_code == 401
    assert login(client, data).status_code == 401
    data["password"] = payload["new_password"]
    h = auth(login(client, data).json()["access_token"])
    assert client.post(base + "/auth/logout", headers=h).is_success
    assert client.get(base + "/me", headers=h).status_code == 401


def test_profile_and_deletion(client, admin):
    info, root, _ = admin
    assert (
        client.post(
            base + "/me/delete", json=dict(password=info["password"], confirm=True), headers=root
        ).status_code
        == 409
    )
    info, h, _ = register(client, root, "person")
    payload = dict(username="ROOT", display_name="Person", bio="Test")
    assert client.patch(base + "/me", headers=h, json=payload).status_code == 409
    payload["username"] = "person2"
    assert client.patch(base + "/me", headers=h, json=payload).json()["bio"] == "Test"
    assert client.post(
        base + "/me/delete", json=dict(password=info["password"], confirm=True), headers=h
    ).is_success
    assert client.get(base + "/me", headers=h).status_code == 401
    assert login(client, info).status_code == 401
    with transaction(client.app.state.engine, False) as db:
        row = db.one("SELECT * FROM users WHERE deleted_at IS NOT NULL")
        assert row and row.email is row.password_hash is row.bio is row.username is None


def test_throttling_and_non_enumeration(client, admin):
    data, _, _ = admin
    bad = dict(data, password="invalid")
    assert login(client, bad).json()["code"] == login(client, identity("unknown")).json()["code"]
    for _ in range(4):
        assert login(client, bad).status_code == 401
    assert login(client, bad).status_code == 429


def test_expired_registration_does_not_create_user(client, admin):
    _, h, _ = admin
    invitation = client.post(base + "/admin/registration-invitations", headers=h).json()
    with transaction(client.app.state.engine) as db:
        db.run("UPDATE registration_invitations SET expires_at=0 WHERE id=?", invitation["id"])
    payload = dict(**identity("late"), invitation_token=invitation["invitation_token"])
    assert client.post(base + "/auth/register", json=payload).status_code == 400
    with transaction(client.app.state.engine, False) as db:
        assert not db.one("SELECT 1 FROM users WHERE email=?", payload["email"])
        assert db.one("SELECT redeemed_at FROM registration_invitations").redeemed_at is None


def test_last_admin_after_promotion(client, admin, monkeypatch):
    from pathlib import Path

    from app import admin as cli

    info, h, _ = admin
    other, successor, _ = register(client, h, "successor")
    body = dict(password=info["password"], confirm=True)
    assert client.post(base + "/me/delete", headers=h, json=body).json()["code"] == "last_admin"
    answers = iter([info["email"], other["email"]])
    monkeypatch.setattr("sys.argv", ["app.admin", "promote"])
    monkeypatch.setattr(cli, "database_path", lambda: Path(client.app.state.engine.url.database))
    monkeypatch.setattr(cli, "getpass", lambda _: info["password"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    cli.main()
    assert client.post(base + "/me/delete", headers=h, json=body).is_success
    assert client.get(base + "/me", headers=successor).json()["admin"]
    body["password"] = other["password"]
    assert (
        client.post(base + "/me/delete", headers=successor, json=body).json()["code"]
        == "last_admin"
    )
