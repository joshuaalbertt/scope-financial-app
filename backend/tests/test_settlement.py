from conftest import register
from test_workspaces import confirm, create, issue, join, spaces
from test_workspaces import group as group

from app.common import transaction


def synthetic_movement(db, w, m):
    owner = db.one("SELECT id FROM memberships WHERE workspace_id=? AND role='owner'", w).id
    item = db.run(
        """INSERT INTO transactions(workspace_id,creator_membership_id,kind,funding_source,
         amount_minor,currency,business_date,status,created_at,updated_at)
         VALUES(?,?,'expense','private',100,'IDR','2026-01-01','active',1,1)""",
        w,
        owner,
    ).lastrowid
    return owner, item


def test_revoked_balance_survives_rejoin_and_anonymization(client, group):
    h, other, w, m, user = group
    path = f"{spaces}/{w}"
    with transaction(client.app.state.engine) as db:
        owner, item = synthetic_movement(db, w, m)
        for uid, amount in [(owner, -100), (m, 100)]:
            db.run(
                "INSERT INTO transaction_allocations VALUES(?,?,?,0,?,0,0)", w, item, uid, amount
            )
    assert client.get(path, headers=h).json()["balance"] == "0.00"
    assert (
        client.post(f"{path}/memberships/{m}/leave", headers=other, json=confirm(2)).status_code
        == 409
    )
    assert client.post(f"{path}/memberships/{m}/revoke", headers=h, json=confirm(2)).is_success
    assert client.post(path + "/close", headers=h, json=confirm(3)).status_code == 409
    rejoin = join(client, other, issue(client, h, w, "viewer")["code"]).json()
    assert rejoin["membership_id"] == m and rejoin["my_balance"] == "1.00"
    create(client, other, "400", kind="private")
    assert client.post(
        "/api/v1/me/delete", headers=other, json=dict(password=user["password"], confirm=True)
    ).is_success
    members = client.get(path + "/memberships", headers=h).json()
    assert members[1]["balance"] == "1.00" and members[1]["display_name"] == "Deleted member"
    assert members[1]["status"] == "revoked"
    with transaction(client.app.state.engine, False) as db:
        assert not db.one("SELECT 1 FROM opening_balances WHERE workspace_id!=?", w)
        assert db.one("SELECT * FROM transactions WHERE id=?", item)


def test_unsettled_debt_claim_and_allocations(client, group):
    h, other, w, m, _ = group
    path = f"{spaces}/{w}"
    engine = client.app.state.engine

    def blocked(reason):
        for route, who in [("/close", h), (f"/memberships/{m}/leave", other)]:
            r = client.post(path + route, headers=who, json=confirm(2))
            assert r.status_code == 409 and r.json()["code"] == reason

    with transaction(engine) as db:
        owner, item = synthetic_movement(db, w, m)
        debt = db.run(
            "INSERT INTO debts(id,workspace_id,origin_transaction_id,creditor,debtor,original_minor,created_at) VALUES(NULL,?,?,?,?,100,1)",
            w,
            item,
            owner,
            m,
        ).lastrowid
    blocked("unresolved_debt_or_claim")
    with transaction(engine) as db:
        db.run(
            "INSERT INTO debt_payments(id,debt_id,amount_minor,status,created_at) VALUES(NULL,?,100,'confirmed',1)",
            debt,
        )
        db.run(
            "INSERT INTO debt_payments(id,debt_id,amount_minor,status,created_at) VALUES(NULL,?,50,'pending',2)",
            debt,
        )
    blocked("unresolved_debt_or_claim")
    with transaction(engine) as db:
        db.run("UPDATE debt_payments SET status='rejected' WHERE status='pending'")
        goal = db.run(
            "INSERT INTO saving_goals(id,workspace_id,title,target_minor) VALUES(NULL,?,'Test',500)",
            w,
        ).lastrowid
        db.run(
            "INSERT INTO goal_contributions VALUES(NULL,?,?,?,100,?,2,'allocate')", w, goal, m, m
        )
    blocked("active_goal_allocations")
    with transaction(engine) as db:
        db.run(
            "INSERT INTO goal_contributions VALUES(NULL,?,?,?,-100,?,3,'release')", w, goal, m, m
        )
    assert client.post(path + "/close", headers=h, json=confirm(2)).is_success


def test_owner_protection_and_succession(client, group):
    h, other, w, m, user = group
    path = f"{spaces}/{w}"
    payload = dict(password=user["password"], confirm=True)
    pending = issue(client, h, w)
    assert client.post(
        f"{path}/memberships/{m}/transfer-owner", headers=h, json=confirm(2)
    ).is_success
    assert client.get(path, headers=other).json()["role"] == "owner"
    prior = client.get(path, headers=h).json()
    assert prior["role"] == "viewer" and prior["permissions"] == []
    assert client.post(path + "/invitations", headers=h, json={"role": "editor"}).status_code == 403
    assert (
        client.post("/api/v1/me/delete", headers=other, json=payload).json()["code"]
        == "transfer_or_close_first"
    )
    _, third, _ = register(client, h, "third")
    assert join(client, third, pending["code"]).status_code == 400
    assert client.post(path + "/close", headers=other, json=confirm(3)).is_success
    assert client.post("/api/v1/me/delete", headers=other, json=payload).is_success


def test_owner_transfer_preserves_shares_and_allows_settled_departure(client, admin):
    _, h, _ = admin
    _, other, _ = register(client, h, "newowner")
    for amount in ["0.00", "500000.00"]:
        first = create(client, h, amount).json()
        w, old_id = first["id"], first["membership_id"]
        path = f"{spaces}/{w}/memberships"
        new_id = join(client, other, issue(client, h, w)["code"]).json()["membership_id"]
        assert client.post(f"{path}/{new_id}/transfer-owner", headers=h, json=confirm(2)).is_success
        members = client.get(path, headers=other).json()
        assert [(r["id"], r["role"], r["balance"]) for r in members] == [
            (old_id, "viewer", amount),
            (new_id, "owner", "0.00"),
        ]
        left = client.post(f"{path}/{old_id}/leave", headers=h, json=confirm(3))
        if amount == "0.00":
            assert left.is_success
            assert client.get(path, headers=h).status_code == 404
            again = join(client, h, issue(client, other, w, "editor")["code"]).json()
            assert again["membership_id"] == old_id and again["role"] == "editor"
            assert again["permissions"] == []
        else:
            assert left.status_code == 409 and left.json()["code"] == "outstanding_balance"
            assert client.get(path, headers=h).json()[0]["status"] == "active"
