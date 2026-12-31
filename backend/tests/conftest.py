import secrets

import pytest
from fastapi.testclient import TestClient

from app.accounts import Identity, bootstrap
from app.db import migrate
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    path = tmp_path / "api.db"
    migrate(path)
    app = create_app(path, secrets.token_bytes(32))
    with TestClient(app) as c:
        yield c


def identity(name):
    return dict(
        email=name + "@example.org",
        username=name,
        display_name=name,
        password=secrets.token_urlsafe(20),
    )


def auth(raw):
    return {"Authorization": "Bearer " + raw}


def login(c, data):
    return c.post("/api/v1/auth/login", json={k: data[k] for k in ["email", "password"]})


@pytest.fixture
def admin(client):
    info = identity("root")
    code = bootstrap(client.app.state.engine, Identity(**info))
    return info, auth(login(client, info).json()["access_token"]), code["recovery_code"]


def register(c, headers, name):
    data = identity(name)
    invite = c.post("/api/v1/admin/registration-invitations", headers=headers).json()
    body = dict(**data, invitation_token=invite["invitation_token"])
    result = c.post("/api/v1/auth/register", json=body)
    assert result.status_code == 201, result.text
    return body, auth(result.json()["access_token"]), result.json()["recovery_code"]
