import csv
import io

from finance_cases import category, draft, prepare, read, send
from test_transfers import movement
from test_workspaces import create
from test_workspaces import group as group

from app.common import transaction


def test_monthly_annual_drilldown_home(client, group):
    h, b, path, a, m, c = prepare(client, group, ["reports.view"])
    income = category(client, h, group[2], "Income", "income")
    unused = category(client, h, group[2], "Empty")
    send(client, h, path + "/transactions", draft(income, "500", kind="income"), status=201)
    split = dict(method="equal", membership_ids=[m, a])
    tx = send(
        client,
        h,
        path + "/transactions",
        draft(c, "200", kind="privately_funded_shared_expense", payer=a, split=split),
        status=201,
    )
    send(client, h, path + "/transactions", draft(c, "50", split=split), status=201)
    send(
        client,
        h,
        path + f"/transactions/{tx['id']}/refunds",
        dict(amount="40", business_date="2025-02-01"),
        status=201,
    )
    send(
        client,
        h,
        path + "/budgets",
        dict(title="Meals", limit="400", category_id=c, year=2025, month=1),
        status=201,
    )
    query = "?year=2025&month=1"
    january = read(client, b, path + "/reports/monthly" + query)
    home = read(client, b, path + "/home" + query)
    assert all(home[k] == january[k] for k in home)
    assert january["ending_balance"] == january["net_cash_flow"] == "450.00"
    assert january["expense"] == "250.00" and home["budget_left"] == "150.00"
    assert (
        january["categories"][1]["category_id"] == unused
        and january["categories"][1]["limit"] is None
    )
    member = read(client, b, path + "/reports/monthly" + query + f"&member={m}")
    assert member["expense"] == "125.00" and member["ending_balance"] == "-25.00"
    feb = read(client, b, path + "/reports/monthly?year=2025&month=2")
    assert feb["starting_balance"] == "450.00" and feb["expense"] == "-40.00"
    annual = read(client, h, path + "/reports/annual?year=2025")
    assert annual["expense"] == "210.00" and annual["income"] == "500.00"
    assert annual["top_categories"][0]["spent"] == "210.00"
    assert len(read(client, h, path + f"/reports/breakdown?year=2025&category={c}")["items"]) == 3
    assert read(client, h, path + "/reports/annual?year=2024")["empty"]
    assert 2025 in read(client, h, path + "/periods")["years"]
    read(client, h, path + "/reports/monthly?month=13&year=2025", 422)
    read(client, b, path + "/exports?year=2025", 403)


def test_export_rights_and_redaction(client, group):
    h, b, path, a, m, c = prepare(client, group, ["data.export"])
    private = create(client, h, "500000", kind="private", name="SecretSource").json()["id"]
    send(client, h, "/api/v1/transfers", movement(private, group[2]), status=201)
    send(client, h, path + "/transactions", draft(c, "25", description=" =1+1"), status=201)
    prefix = path + "/exports"
    read(client, b, path + "/reports/annual?year=2025", 403)
    read(client, b, prefix + "?year=2025&dataset=reports", 403)
    preview = read(client, b, prefix + "/preview?year=2025")
    output = read(client, b, prefix + "?year=2025")["data"]
    assert {k: len(v) for k, v in output.items()} == preview["counts"]
    assert "reports" not in output and "other_workspace" not in output["transfers"][0]
    assert "SecretSource" not in str(output) and "SecretSource" not in str(preview)
    response = client.get(prefix + "?year=2025&format=csv", headers=b)
    assert response.is_success and "SecretSource" not in response.text
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert any(row.get("description") == "' =1+1" and row["cash_delta"] == "-25.00" for row in rows)
    summary = read(client, h, prefix + "?year=2025&dataset=reports")["data"]["reports"][0]
    assert (
        summary["income"] == "0.00"
        and summary["ending_balance"] == "299975.00"
        and summary["expense"] == "25.00"
    )
    send(
        client, h, path + f"/memberships/{m}/permissions", dict(version=3, permissions=[]), "PATCH"
    )
    read(client, b, prefix + "?year=2025", 403)


def test_private_removal_keeps_shared_leg(client, group):
    h, b, path, a, m, c = prepare(client, group, ["transaction.create"])
    w = create(client, b, "600000", kind="private", name="SecretSource").json()["id"]
    cat = category(client, b, w)
    private = f"/api/v1/workspaces/{w}"
    send(
        client,
        b,
        private + "/transactions",
        draft(cat, "20", description="PrivateNote"),
        status=201,
    )
    send(
        client,
        b,
        private + "/goals",
        dict(scope="personal", title="PrivateGoal", initial_allocation="1", target="5"),
        status=201,
    )
    send(client, b, "/api/v1/transfers", movement(w, group[2]), status=201)
    send(client, b, "/api/v1/me/delete", dict(password=group[-1]["password"], confirm=True))
    assert read(client, h, path + "/balances")["balance"] == "300000.00"
    with transaction(client.app.state.engine, False) as db:
        assert not db.one("PRAGMA foreign_key_check")
        assert not db.one("SELECT 1 FROM transactions WHERE workspace_id=?", w)
        assert not db.one("SELECT 1 FROM saving_goals WHERE workspace_id=?", w)
        assert not db.one("SELECT 1 FROM transaction_revisions WHERE snapshot LIKE '%PrivateNote%'")
        link = db.one("SELECT * FROM transfers")
        assert link.source_tx is None and link.fee_tx is None and link.destination_tx


def test_preferences(client, group):
    h, b, path, a, m, c = prepare(client, group)
    p = "/api/v1/me/preferences"
    send(client, h, p, dict(home_order=["goals"]), "PUT", status=422)
    r = send(
        client, h, p, dict(home_order=["goals", "budget_left"], theme="dark", language="id"), "PUT"
    )
    assert read(client, h, p) == r and read(client, b, p)["language"] == "en"
    send(client, h, path + "/period", dict(year=2023), "PUT")
    assert read(client, h, path + "/period") == dict(year=2023, month=None)
    assert read(client, b, path + "/period")["month"] is not None
