from uuid import uuid4

from finance_cases import category, read, send
from test_debts import setup
from test_workspaces import create, issue, spaces
from test_workspaces import group as group

from app.common import now


def test_openapi_scope_and_errors(client, contract):
    doc = client.get("/openapi.json").json()
    ids = set()
    public = {"/health", "/auth/register", "/auth/login", "/auth/recover"}
    for (method, path), op in contract.operations.items():
        assert path.startswith("/api/v1/")
        assert op["operationId"] not in ids
        ids.add(op["operationId"])
        if path.removeprefix("/api/v1") not in public:
            assert op["security"] == [{"HTTPBearer": []}]
        assert op["responses"]["422"]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/Error"
        }
        assert any(status.startswith("2") for status in op["responses"])
    assert len(ids) == sum(map(len, doc["paths"].values()))
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/me").status_code == 401
    assert client.post("/api/v1/auth/login", content=b"{").status_code == 422
    assert (
        client.post("/api/v1/auth/login", headers={"Content-Length": "1500001"}).status_code == 413
    )


def test_client_retry_contract(client, admin):
    key = uuid4()
    first = create(client, admin[1], key=key)
    assert first.status_code == 201
    assert create(client, admin[1], key=key).json() == first.json()
    assert create(client, admin[1], amount="1", key=key).status_code == 409


def test_workspace_lists_and_release(client, admin):
    h = admin[1]
    w = create(client, h, "100").json()["id"]
    path = f"{spaces}/{w}"
    other = create(client, h, kind="private", name="Personal").json()
    destinations = read(client, h, path + "/transfer-destinations")
    assert [x["id"] for x in destinations] == [other["id"]]
    invitation = issue(client, h, w)
    pending = read(client, h, path + "/invitations")
    assert pending[0]["id"] == invitation["id"] and "code" not in pending[0]
    c = category(client, h, w)
    send(client, h, f"{path}/categories/{c}", dict(version=1, name="Fuel"), "PATCH")
    assert read(client, h, path + "/categories")[0]["name"] == "Fuel"

    goal = send(
        client,
        h,
        path + "/goals",
        dict(title="Trip", target="100", scope="personal", initial_allocation="50"),
        status=201,
    )
    url = f"{path}/goals/{goal['id']}/release"
    payload = dict(version=1, amount="25")
    preview = send(client, h, url + "/preview", payload)
    assert read(client, h, path + "/balances")["unallocated"] == preview["before"] == "50.00"
    result = send(client, h, url, payload)
    assert result["balances"]["unallocated"] == preview["after"] == "75.00"


def test_cancel_reminder_and_read_notification(client, group):
    h, member, _, _, d, _ = setup(client, group)
    path = d + "/reminders"
    item = send(client, h, path, dict(due_at=now() + 3600))
    assert send(client, h, f"{path}/{item['id']}/cancel")["status"] == "cancelled"
    assert send(client, h, path)["status"] == "sent"
    inbox = "/api/v1/notifications"
    event = next(x for x in read(client, member, inbox) if x["type"] == "debt.reminder")
    url = f"{inbox}/{event['id']}/read"
    send(client, h, url, status=404)
    assert send(client, member, url)["read"]
    assert next(x for x in read(client, member, inbox) if x["id"] == event["id"])["read_at"]
