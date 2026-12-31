from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from finance_cases import prepare, read, send
from test_workspaces import create
from test_workspaces import group as group

from app.common import transaction
from app.services.ledger import post


def movement(source, dest, **kw):
    return dict(
        dict(
            source=source,
            destination=dest,
            principal="300000",
            fee="2500",
            business_date="2025-02-01",
            confirm=True,
        ),
        **kw,
    )


def test_transfer_privacy_and_retry(client, group):
    h, b, w, _, _ = group
    private = create(client, h, "500000", kind="private", name="Confidential").json()["id"]
    p = "/api/v1/transfers"
    key = uuid4()
    body = movement(private, w)
    r = send(client, h, p, body, key=key, status=201)
    assert r["total_outflow"] == "302500.00" and r == send(client, h, p, body, key=key, status=201)
    assert read(client, h, f"/api/v1/workspaces/{private}")["balance"] == "197500.00"
    x = f"/api/v1/workspaces/{w}"
    assert read(client, b, x)["balance"] == "300000.00"
    assert read(client, h, x + "/transfers")[0]["other_name"] == "Confidential"
    assert set(read(client, b, x + "/transfers")[0]) == {
        "transaction_id",
        "business_date",
        "currency",
        "kind",
        "principal",
    }
    with transaction(client.app.state.engine, False) as db:
        assert db.one("SELECT COUNT(*) n FROM transfers").n == 1
        assert (
            db.one(
                "SELECT SUM(expense_delta_minor) e,SUM(income_delta_minor) inc FROM transaction_allocations"
            ).e
            == 250000
        )
        assert db.one("SELECT COUNT(*) n FROM transactions").n == 3


def test_transfer_rollback_recheck(client, group):
    h, b, path, _, m, _ = prepare(client, group, ["transaction.create"])
    w = group[2]
    x = create(client, b, "100", kind="private").json()["id"]
    usd = create(client, b, kind="private", currency="USD").json()["id"]
    p = "/api/v1/transfers"
    for d in [
        movement(x, x),
        movement(x, usd),
        movement(x, w, principal="0"),
        movement(x, w, confirm=False),
        movement(x, w, other_amount="5"),
    ]:
        send(client, b, p, d, status=422)
    body = movement(x, w, fee="0")

    def fail_second(*args, **kw):
        if args[3] == "transfer_in":
            raise HTTPException(503, "injected_failure")
        return post(*args, **kw)

    key = uuid4()
    with patch("app.transfers.post", side_effect=fail_second):
        send(client, b, p, body, key=key, status=503)
    with transaction(client.app.state.engine, False) as db:
        for table in [
            "transactions",
            "transaction_allocations",
            "transfers",
            "transaction_revisions",
        ]:
            assert not db.one("SELECT 1 FROM " + table)
        assert not db.one("SELECT 1 FROM receipts WHERE request_key=?", str(key))
    assert send(client, b, p, body, key=key, status=201)["fee"] is None
    send(client, b, p + "/preview", {k: v for k, v in body.items() if k != "confirm"})
    send(client, h, path + f"/memberships/{m}/revoke", dict(version=3, confirm=True))
    for k in [key, uuid4()]:
        send(client, b, p, body, key=k, status=404)
