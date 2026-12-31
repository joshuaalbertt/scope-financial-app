from finance_cases import category, draft, prepare, read, send
from test_workspaces import group as group

from app.common import transaction


def test_allocations_releases_and_shortfall(client, group):
    h, b, path, a, m, c = prepare(client, group, ["goals.manage"])
    p = path + "/goals"
    inc = category(client, h, group[2], "Pay", "income")
    send(
        client,
        h,
        path + "/transactions",
        draft(inc, "500", kind="income", split=dict(method="equal", membership_ids=[a, m])),
        status=201,
    )
    goal = dict(title="Trip", target="1000", scope="shared", initial_allocation="200")
    send(client, h, p, dict(goal, target_date="2001-01-01"), status=422)
    send(client, h, p, dict(goal, initial_allocation="251"), status=409)
    assert not read(client, h, p)
    x = send(client, h, p, goal, status=201)
    assert x["progress_percent"] == "20.00" and x["balances"]["unallocated"] == "300.00"
    g = p + "/" + str(x["id"])
    with transaction(client.app.state.engine) as db:
        db.run("UPDATE saving_goals SET target_date='2001-01-01'")
    assert send(client, h, g, dict(version=1, title="Holiday"), "PATCH")["past_due"]
    send(client, b, g + "/contributions", dict(version=2, amount="150"))
    v = send(client, h, p, dict(goal, scope="personal", initial_allocation="0"), status=201)
    private = p + "/" + str(v["id"])
    send(client, b, private + "/contributions", dict(version=1, amount="10"), status=403)
    send(client, b, g + "/release", dict(version=3, amount="151"), status=409)
    send(
        client,
        h,
        g + "/reallocate",
        dict(version=3, destination=v["id"], destination_version=1, amount="50"),
    )
    assert read(client, h, private)["allocated"] == "50.00"
    y = send(client, h, path + "/transactions", draft(c, "100"), status=201)
    assert y["shortfalls"][0]["shortfall"] == "50.00"
    z = send(client, h, g + "/cancel", dict(version=4, confirm=True))
    assert z["allocated"] == "0.00" and z["balances"]["balance"] == "400.00"
    assert [x["unallocated"] for x in z["balances"]["members"]] == ["100.00", "250.00"]
    assert len(read(client, h, g)["history"]) == 5


def test_budget_period_scope_and_usage(client, group):
    h, b, path, a, m, c = prepare(client, group)
    p = path + "/budgets"
    data = dict(
        title="Food",
        category_id=c,
        year=2025,
        month=1,
        limit="0",
        icon_key="food",
        color_key="blue",
    )
    send(client, b, p, data, status=403)
    first = send(client, h, p, data, status=201)
    assert not first["exceeded"] and first["usage_percent"] is None
    send(client, h, p, data, status=409)
    member = send(client, h, p, dict(data, membership_id=m, limit="120"), status=201)
    send(client, h, p, dict(data, membership_id=m), status=409)
    feb = send(client, h, p, dict(data, month=2, limit="20"), status=201)
    t = send(
        client,
        h,
        path + "/transactions",
        draft(
            c,
            "200",
            kind="privately_funded_shared_expense",
            payer=a,
            split=dict(method="equal", membership_ids=[a, m]),
        ),
        status=201,
    )
    send(
        client,
        h,
        path + f"/transactions/{t['id']}/refunds",
        dict(amount="20", business_date="2025-01-20"),
        status=201,
    )
    x = read(client, h, p + "/" + str(first["id"]))
    assert x["exceeded"] and x["remaining"] == "-180.00" and x["usage_percent"] is None
    v = send(client, h, p + "/" + str(member["id"]), dict(title="Custom", version=1), "PATCH")
    assert v["spent"] == "90.00" and v["usage_percent"] == "75.00" and v["title"] == "Custom"
    assert read(client, h, p + "/" + str(feb["id"]))["remaining"] == "20.00"
    send(client, h, p + "/" + str(feb["id"]) + "/archive", dict(version=1))
    assert len(read(client, b, p)) == 2
