from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from finance_cases import draft, prepare, read, send
from test_workspaces import group as group
from test_workspaces import issue, join

from app.common import now, transaction
from app.debts import run_due
from app.main import create_app


def setup(client, group, viewer=False):
    h, b, path, a, m, c = prepare(client, group)
    if viewer:
        send(client, h, path + f"/memberships/{m}/revoke", dict(confirm=True, version=2))
        join(client, b, issue(client, h, group[2], "viewer")["code"])
    data = draft(
        c,
        kind="privately_funded_shared_expense",
        payer=a,
        split=dict(method="equal", membership_ids=[a, m]),
    )
    x = send(client, h, path + "/transactions", data, status=201)
    d = read(client, b, path + "/debts")["items"][0]["id"]
    return h, b, path, path + f"/transactions/{x['id']}", path + f"/debts/{d}", data


def claim(client, b, d, amount="100000", status=201, day="2025-01-16"):
    result = send(client, b, d + "/payments", dict(amount=amount, payment_date=day), status=status)
    if status == 201:
        return d + f"/payments/{result['id']}"


def test_settlement_refund_and_reverse(client, group):
    h, b, path, t, d, body = setup(client, group, viewer=True)
    send(client, b, path + "/transactions", body, status=403)
    claim(client, h, d, status=403)
    p = claim(client, b, d, "40000")
    claim(client, b, d, "70000", 409)
    send(client, b, p + "/confirm", status=403)
    send(client, h, p + "/reject", dict(reason=" "), status=422)
    send(client, h, p + "/reject", dict(reason="Missing receipt"))
    p = claim(client, b, d, "40000")
    send(client, h, p + "/confirm")
    assert read(client, b, d)["outstanding"] == "60000.00"
    p = claim(client, b, d, "60000")
    send(client, h, p + "/confirm")
    send(client, h, t + "/cancel", dict(reason="test", version=1), status=409)
    data = dict(amount="50000", business_date="2025-02-14")
    preview = send(client, h, t + "/refunds/preview", data)
    assert preview["debts"][1]["outstanding"] == "25000.00"
    assert len(read(client, h, path + "/debts")["items"]) == 1
    send(client, h, t + "/refunds", data, status=201)
    send(client, h, t + "/refunds", dict(data, amount="150000.01"), status=409)
    original = read(client, b, d)
    assert original["confirmed"] == "100000.00" and original["outstanding"] == "0.00"
    assert original["payments"][0]["rejection_reason"] == "Missing receipt"
    reverse = read(client, b, path + "/debts")["items"][0]
    assert reverse["reversed_from"] == original["id"] and reverse["outstanding"] == "25000.00"
    reverse_path = path + "/debts/" + str(reverse["id"])
    claim(client, h, reverse_path, "25000", status=422)
    p = claim(client, h, reverse_path, "25000", day="2025-02-15")
    send(client, b, p + "/confirm")
    assert read(client, b, path + "/balances")["balance"] == "0.00"
    correction = send(
        client,
        h,
        t + "/corrections",
        dict(corrected_amount="180000", business_date="2025-02-15", reason="Revised bill"),
        status=201,
    )
    assert correction["debts"][1]["outstanding"] == "10000.00"
    assert read(client, h, t)["amount"] == "200000.00"


def test_concurrent_confirmation_and_claim_change(client, group):
    h, b, path, t, d, _ = setup(client, group)
    p = claim(client, b, d, "30000")
    with ThreadPoolExecutor(2) as pool:
        rs = list(
            pool.map(
                lambda _: client.post(
                    p + "/confirm", json={}, headers={**h, "Idempotency-Key": str(uuid4())}
                ),
                range(2),
            )
        )
    assert sorted(r.status_code for r in rs) == [200, 409]
    p = claim(client, b, d, "70000")
    send(client, h, t + "/refunds", dict(amount="40000", business_date="2025-02-14"), status=201)
    send(client, h, p + "/confirm", status=409)
    send(client, h, p + "/reject", dict(reason="Amount adjusted"))
    assert read(client, h, d)["outstanding"] == "50000.00"


def notices(c, b):
    return [r for r in read(c, b, "/api/v1/notifications") if r["type"] == "debt.reminder"]


def test_restart_reminder_and_suppression(client, group):
    h, b, path, t, d, _ = setup(client, group)
    url = d + "/reminders"
    send(client, b, url, status=403)
    assert send(client, h, url)["status"] == "sent"
    assert notices(client, b)[0]["lock_screen"] == "Scope"
    delay = dict(due_at=now() + 3600)
    r = send(client, h, url, delay)
    assert r["status"] == "pending"
    engine = client.app.state.engine
    with transaction(engine) as db:
        db.run("UPDATE debt_reminders SET due_at=1 WHERE id=?", r["id"])
    for _ in range(2):
        with TestClient(create_app(Path(engine.url.database), client.app.state.key)) as restarted:
            assert len(notices(restarted, b)) == 2
    send(client, h, url, delay)
    p = claim(client, b, d)
    send(client, h, p + "/confirm")
    assert read(client, h, url)[-1]["status"] == "cancelled" and not notices(client, b)
    send(client, h, url, status=409)


def test_dispatch_denied_after_revocation(client, group):
    h, b, path, t, d, _ = setup(client, group)
    send(client, h, d + "/reminders", dict(due_at=now() + 1000))
    send(client, h, path + f"/memberships/{group[3]}/revoke", dict(version=2, confirm=True))
    engine = client.app.state.engine
    with transaction(engine) as db:
        db.run("UPDATE debt_reminders SET due_at=1")
    run_due(engine)
    assert notices(client, b) == []
    assert read(client, h, d + "/reminders")[0]["status"] == "cancelled"
