from uuid import uuid4

from test_workspaces import spaces


def send(client, h, path, payload=None, method="POST", key=None, status=200):
    r = client.request(
        method, path, headers={**h, "Idempotency-Key": str(key or uuid4())}, json=payload or {}
    )
    assert r.status_code == status, (path, r.status_code, r.text[:300])
    return r.json()


def read(client, h, path, status=200):
    r = client.get(path, headers=h)
    assert r.status_code == status, r.text[:200]
    return r.json()


def category(client, h, w, name="Meal", direction="expense"):
    return send(
        client, h, f"{spaces}/{w}/categories", dict(name=name, direction=direction), status=201
    )["id"]


def draft(c, amount="200000", **kw):
    return dict(
        dict(
            kind="shared_cash_expense",
            amount=amount,
            currency="IDR",
            business_date="2025-01-15",
            category_id=c,
        ),
        **kw,
    )


def prepare(client, group, perms=None):
    h, other, w, m, _ = group
    path = f"{spaces}/{w}"
    a = read(client, h, path)["membership_id"]
    c = category(client, h, w)
    if perms:
        send(
            client,
            h,
            f"{path}/memberships/{m}/permissions",
            dict(version=2, permissions=perms),
            "PATCH",
        )
    return h, other, path, a, m, c
