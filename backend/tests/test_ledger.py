from random import Random
from uuid import uuid4

from finance_cases import draft, prepare, read, send
from test_workspaces import group as group

from app.domain.amounts import Split


def test_split_properties():
    r = Random(17)
    for _ in range(500):
        ids = r.sample(range(1, 81), r.randint(1, 35))
        n = r.randint(1, 2**63 - 1)
        shares = Split(method="equal", membership_ids=ids).calculate(n)
        assert sum(shares.values()) == n and min(shares.values()) >= 0
        assert shares == Split(method="equal", membership_ids=sorted(ids)).calculate(n)
        assert max(shares.values()) - min(shares.values()) <= 1
    assert Split(method="equal", membership_ids=[33, 22, 11]).calculate(10000000) == {
        11: 3333334,
        22: 3333333,
        33: 3333333,
    }
    assert Split(method="percentage", membership_ids=[1, 2], values=["33.333", "66.667"]).calculate(
        10000
    ) == {1: 3333, 2: 6667}


def test_create_edit_cancel(client, group):
    h, b, path, a, m, c = prepare(client, group, ["transaction.create", "transaction.edit_own"])
    p = path + "/transactions"
    data = draft(c, split=dict(method="fixed", membership_ids=[a, m], values=["90000", "110000"]))
    preview = send(client, b, p + "/preview", data)
    assert preview["cash_delta"] == "-200000.00" and read(client, h, p)["items"] == []
    key = uuid4()
    x = send(client, b, p, data, key=key, status=201)
    assert x == send(client, b, p, data, key=key, status=201)
    send(client, b, p, dict(data, amount="2000"), key=key, status=409)
    t = p + "/" + str(x["id"])
    assert read(client, b, path + "/balances")["members"][1]["balance"] == "-110000.00"
    changed = draft(c, "500", reason="typo", version=1)
    send(client, h, t, changed, "PATCH", status=403)
    send(client, b, t, changed, "PATCH")
    send(client, b, t, changed, "PATCH", status=409)
    d = send(client, h, t + "/disputes", dict(reason="Check"), status=403)
    assert d["code"] == "forbidden"
    i = send(client, b, t + "/disputes", dict(reason="Check"))["id"]
    send(client, h, t + f"/disputes/{i}", dict(reason=" "), "PATCH", status=422)
    send(client, h, t + f"/disputes/{i}", dict(reason="Discussed"), "PATCH")
    assert read(client, h, path + "/balances")["balance"] == "-500.00"
    send(client, b, t + "/cancel", dict(version=2, reason="duplicate"))
    assert len(read(client, h, t)["revisions"]) == 3
    assert read(client, h, path + "/balances")["balance"] == "0.00"
    send(client, h, path + f"/categories/{c}/delete", dict(version=1, confirm=True), status=409)
    send(client, h, path + f"/categories/{c}/archive", dict(version=1))
    send(client, h, p, data, status=422)
    assert read(client, h, p)["items"][0]["status"] == "cancelled"


def test_bad_entries_and_reconciliation(client, group):
    h, b, path, a, m, c = prepare(client, group)
    p = path + "/transactions"
    send(client, b, p, draft(c), status=403)
    for field in [
        dict(business_date="2999-01-01"),
        dict(business_date="2025-02-29"),
        dict(amount="0"),
        dict(currency="USD"),
        dict(split=dict(method="percentage", membership_ids=[a, m], values=["30", "69.99"])),
        dict(split=dict(method="fixed", membership_ids=[a, m], values=["1", "1"])),
        dict(split=dict(method="equal", membership_ids=[a, a])),
        dict(split=dict(method="equal", membership_ids=[9000])),
    ]:
        send(client, h, p, dict(draft(c), **field), status=422)
    r = path + "/reconciliations"
    i = send(client, h, r, dict(observed="100"))["id"]
    fix = r + f"/{i}/correct"
    body = dict(allocations=[dict(membership_id=a, delta="80")], reason="Counted")
    send(client, h, fix, body, status=422)
    body["allocations"].append(dict(membership_id=m, delta="20"))
    send(client, h, fix, body)
    send(client, h, fix, body, status=409)
    assert read(client, h, path + "/balances")["balance"] == "100.00"
    send(client, h, p, draft(c, "5"), status=201)
    first = read(client, h, p + "?limit=1")
    second = read(client, h, p + "?limit=1&cursor=" + first["next_cursor"])
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert read(client, h, path + "/balances")["balance"] == "95.00"
