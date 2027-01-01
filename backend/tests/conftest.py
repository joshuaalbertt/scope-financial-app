import secrets

import pytest
from contract import Contract
from fastapi.testclient import TestClient

from app.accounts import Identity, bootstrap
from app.db import migrate
from app.main import create_app


@pytest.fixture(autouse=True)
def isolate_backup(monkeypatch):
    monkeypatch.delenv("SCOPE_BACKUP_DIR", raising=False)
    monkeypatch.delenv("SCOPE_BACKUP_KEY_FILE", raising=False)


def pytest_addoption(parser):
    parser.addoption(
        "--check-api-coverage",
        action="store_true",
        help="Require a validated success for each documented API operation",
    )


@pytest.fixture(scope="session")
def contract(tmp_path_factory, request):
    app = create_app(tmp_path_factory.mktemp("contract") / "spec.db", secrets.token_bytes(32))
    try:
        contract = Contract(app.openapi())
    finally:
        app.state.engine.dispose()
    yield contract
    if request.config.getoption("--check-api-coverage"):
        count, missing = contract.coverage()
        reporter = request.config.pluginmanager.get_plugin("terminalreporter")
        if reporter:
            reporter.write_line(
                f"OpenAPI: {count}/{len(contract.operations)} operations with validated 2xx responses"
            )
        assert not missing, sorted(missing)


@pytest.fixture
def client(tmp_path, contract):
    path = tmp_path / "live" / "api.db"
    migrate(path)
    app = create_app(path, secrets.token_bytes(32))
    with TestClient(app) as c:
        c.event_hooks["response"].append(contract.check)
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
