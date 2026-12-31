from uuid import uuid4

from finance_cases import category, draft, prepare, read, send
from test_transfers import movement
from test_workspaces import create
from test_workspaces import group as group

from app.common import transaction
from app.services.finance import today
from app.workspaces import membership


def test_end_to_end_transfer_spending_and_reservation(client, group):
    h, b, path, a, m, c = prepare(client, group, ["reports.view", "data.export"])
    w = group[2]
    x = create(client, h, "500000", kind="private").json()["id"]
    with transaction(client.app.state.engine, False) as db:
        db.uid = db.one("SELECT user_id FROM memberships WHERE id=?", a).user_id
        day = today(membership(db, w))
    period = "?year=" + day[:4] + "&month=" + str(int(day[5:7]))
    body = movement(x, w, business_date=day)
    key = uuid4()
    for _ in range(2):
        send(client, h, "/api/v1/transfers", body, key=key, status=201)
    source = read(client, h, f"/api/v1/workspaces/{x}/reports/monthly" + period)
    assert source["expense"] == "2500.00" and source["transfer_out"] == "300000.00"
    assert source["ending_balance"] == "197500.00" and source["income"] == "0.00"
    g = send(
        client,
        h,
        path + "/goals",
        dict(scope="personal", title="Trip", target="500000"),
        status=201,
    )
    url = path + f"/goals/{g['id']}/contributions"
    allocation = dict(amount="250000", version=1)
    pre = send(client, h, url + "/preview", allocation)
    assert pre["after"] == "50000.00" and pre["before"] == pre["cash"] == "300000.00"
    assert read(client, h, path + "/balances")["unallocated"] == "300000.00"
    send(client, h, url, allocation)
    spend = send(
        client, h, path + "/transactions", draft(c, "80000", business_date=day), status=201
    )
    assert spend["shortfalls"][0]["shortfall"] == "30000.00"
    assert len(read(client, h, path + "/transactions?q=mEaL")["items"]) == 1
    dashboard = read(client, b, path + "/home" + period)
    report = read(client, b, path + "/reports/monthly" + period)
    export = read(client, b, path + "/exports" + period)["data"]
    assert (
        report["ending_balance"]
        == dashboard["ending_balance"]
        == export["reports"][0]["ending_balance"]
        == "220000.00"
    )
    assert report["income"] == "0.00" and report["expense"] == "80000.00"
    assert report["transfer_in"] == "300000.00" and "other_workspace" not in export["transfers"][0]
    with transaction(client.app.state.engine, False) as db:
        assert db.one("PRAGMA integrity_check")["integrity_check"] == "ok"
        assert not db.one("PRAGMA foreign_key_check")


def test_closed_transfer_and_overflow_rollback(client, group):
    h, b, path, a, m, c = prepare(client, group)
    w = group[2]
    x = create(client, h, kind="private").json()["id"]
    send(client, h, f"/api/v1/workspaces/{x}/close", dict(version=1, confirm=True))
    send(client, h, "/api/v1/transfers", movement(w, x), status=404)
    income = category(client, h, w, "Income", "income")
    p = path + "/transactions"
    send(client, h, p, draft(income, "92233720368547758.07", kind="income"), status=201)
    send(client, h, p, draft(income, "0.01", kind="income"), status=422)
    assert read(client, h, path + "/balances")["balance"] == "92233720368547758.07"
    assert len(read(client, h, p)["items"]) == 1


def test_former_creator_correction_and_unused_category(client, group):
    h, b, path, a, m, c = prepare(client, group, ["transaction.create"])
    unused = category(client, h, group[2], "Unused")
    send(client, h, path + f"/categories/{unused}/delete", dict(version=1, confirm=True))
    t = send(client, b, path + "/transactions", draft(c, "20"), status=201)
    url = path + f"/transactions/{t['id']}/corrections"
    correction = dict(reason="Duplicate", corrected_amount="0", business_date="2025-01-16")
    send(client, h, url, correction, status=403)
    send(client, h, path + f"/memberships/{m}/revoke", dict(version=3, confirm=True))
    send(client, h, url, correction, status=201)
    assert read(client, h, path + "/balances")["balance"] == "0.00"
    assert read(client, h, path + "/transactions")["items"][1]["amount"] == "20.00"
