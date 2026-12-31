from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from conftest import register
from fastapi import HTTPException

from app.common import transaction
from app.workspaces import Permission, require_permission

spaces = "/api/v1/workspaces"
redeem = "/api/v1/workspace-invitations/redeem"


def create(client, h, amount="0", key=None, **kw):
    body = dict(name="Test", kind="shared", opening_balance=amount)
    body.update(kw)
    return client.post(spaces, headers={**h, "Idempotency-Key": str(key or uuid4())}, json=body)


def issue(client, h, w, role="editor"):
    result = client.post(f"{spaces}/{w}/invitations", headers=h, json={"role": role})
    assert result.status_code == 201, result.text
    return result.json()


def join(client, h, code):
    return client.post(redeem, headers=h, json={"code": code})


def confirm(version):
    return {"confirm": True, "version": version}


@pytest.fixture
def group(client, admin):
    _, root, _ = admin
    person, other, _ = register(client, root, "alex")
    w = create(client, root).json()["id"]
    member = join(client, other, issue(client, root, w)["code"]).json()["membership_id"]
    return root, other, w, member, person


@pytest.mark.parametrize(
    "value", ["-10", "1.001", "1e2", "NaN", 20, True, 1.01, "92233720368547758.08", ""]
)
def test_invalid_money(client, admin, value):
    assert create(client, admin[1], value).status_code == 422
    assert client.get(spaces, headers=admin[1]).json() == []


def test_opening_and_version(client, admin):
    _, h, _ = admin
    key = uuid4()
    assert create(client, h, "500000.50", owner_share="1").status_code == 422
    r = create(client, h, "500000.50", key, owner_share="500000.5")
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["balance"] == first["my_balance"] == "500000.50"
    assert first == create(client, h, "500000.50", key, owner_share="500000.5").json()
    assert create(client, h, "999", key).status_code == 409
    assert len(client.get(spaces, headers=h).json()) == 1
    path = f"{spaces}/{first['id']}"
    assert client.patch(path, headers=h, json=dict(version=1, currency="USD")).status_code == 409
    assert client.patch(path, headers=h, json=dict(version=1, timezone="../bad")).status_code == 422
    updated = client.patch(
        path, headers=h, json=dict(version=1, timezone="Pacific/Honolulu")
    ).json()
    assert first["opening_date"] == updated["opening_date"]
    assert client.patch(path, headers=h, json=dict(version=1, name="stale")).status_code == 409
    assert client.post(path + "/close", headers=h, json=confirm(2)).status_code == 409
    with transaction(client.app.state.engine, False) as db:
        assert db.one("SELECT amount_minor FROM opening_shares").amount_minor == 50000050
        assert not db.rows("SELECT * FROM transactions")


def test_replay_concurrent_create(client, admin):
    key = uuid4()
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: create(client, admin[1], key=key), range(2)))
    assert all(r.is_success for r in results)
    assert results[0].json() == results[1].json()
    assert len(client.get(spaces, headers=admin[1]).json()) == 1


def test_nonmember_and_private(client, admin):
    _, admin_h, _ = admin
    _, h, _ = register(client, admin_h, "alex")
    w = create(client, h, kind="private").json()["id"]
    path = f"{spaces}/{w}"
    assert (
        client.post(path + "/invitations", headers=h, json=dict(role="viewer")).status_code == 409
    )
    assert client.get(path, headers=admin_h).status_code == 404
    assert client.get(path + "/memberships", headers=admin_h).status_code == 404
    assert client.get(spaces, headers=admin_h).json() == []
    assert client.post(path + "/close", headers=admin_h, json=confirm(1)).status_code == 404


def test_scoped_single_use(client, admin):
    _, h, _ = admin
    _, member, _ = register(client, h, "other")
    w = create(client, h, "500000").json()["id"]
    code = issue(client, h, w)["code"]
    assert len(code) == 6 and code.isdigit()
    assert (
        client.post(redeem, headers=member, json=dict(code=code, workspace_id=w + 1)).status_code
        == 400
    )
    with ThreadPoolExecutor(2) as pool:
        rs = list(pool.map(lambda _: join(client, member, code), range(2)))
    assert sorted(r.status_code for r in rs) == [200, 400]
    data = next(r.json() for r in rs if r.is_success)
    assert data["balance"] == "500000.00" and data["my_balance"] == "0.00"


def test_invite_revoke_expiry_limit(client, admin):
    _, h, _ = admin
    _, other, _ = register(client, h, "other")
    w = create(client, h).json()["id"]
    denied = issue(client, h, w)
    assert client.post(f"{spaces}/{w}/invitations/{denied['id']}/revoke", headers=h).is_success
    assert join(client, other, denied["code"]).status_code == 400
    expired = issue(client, h, w)
    with transaction(client.app.state.engine) as db:
        assert (
            db.one("SELECT digest FROM workspace_invitations WHERE id=?", expired["id"]).digest
            != expired["code"]
        )
        db.run("UPDATE workspace_invitations SET expires_at=0")
    for _ in range(5):
        assert join(client, other, expired["code"]).status_code == 400
    assert join(client, other, expired["code"]).status_code == 429


def test_scoped_grants_and_rejoin(client, group):
    h, other, w, m, _ = group
    path = f"{spaces}/{w}"
    perm = f"{path}/memberships/{m}/permissions"
    grants = dict(permissions=["reports.view"], version=2)
    assert client.patch(perm, headers=other, json=grants).status_code == 403
    assert (
        client.patch(perm, headers=h, json=dict(version=2, permissions=["owner"])).status_code
        == 422
    )
    assert client.patch(perm, headers=h, json=grants).is_success
    assert client.get(path, headers=other).json()["permissions"] == ["reports.view"]
    with transaction(client.app.state.engine, False) as db:
        db.uid = db.one("SELECT user_id FROM memberships WHERE id=?", m).user_id
        require_permission(db, w, Permission.REPORT)
        with pytest.raises(HTTPException):
            require_permission(db, w, Permission.EXPORT)
    assert client.post(f"{path}/memberships/{m}/revoke", headers=h, json=confirm(3)).is_success
    assert client.get(path, headers=other).status_code == 404
    new = join(client, other, issue(client, h, w, "viewer")["code"]).json()
    assert new["membership_id"] == m and new["permissions"] == [] and new["role"] == "viewer"
    assert client.patch(perm, headers=h, json=dict(grants, version=5)).status_code == 409
    assert client.patch(path, headers=other, json=dict(version=5, name="bad")).status_code == 403
    assert client.post(f"{path}/memberships/{m}/leave", headers=other, json=confirm(5)).is_success


def test_closure(client, group):
    h, other, w, m, _ = group
    path = f"{spaces}/{w}"
    invite = issue(client, h, w)
    assert client.post(path + "/close", headers=other, json=confirm(2)).status_code == 403
    assert (
        client.post(path + "/close", headers=h, json=dict(confirm=False, version=2)).status_code
        == 422
    )
    assert client.post(path + "/close", headers=h, json=confirm(2)).is_success
    for headers in [h, other]:
        assert client.get(path, headers=headers).status_code == 404
        assert client.get(spaces, headers=headers).json() == []
    assert join(client, other, invite["code"]).status_code == 400
    with transaction(client.app.state.engine, False) as db:
        assert db.one("SELECT closed_at FROM workspaces").closed_at
        assert db.one(
            "SELECT revoked_at FROM workspace_invitations WHERE id=?", invite["id"]
        ).revoked_at
        assert db.one("SELECT * FROM opening_balances")
        assert len(db.rows("SELECT * FROM memberships")) == 2
        assert db.one("SELECT * FROM audit_events WHERE action='workspace.closed'")
