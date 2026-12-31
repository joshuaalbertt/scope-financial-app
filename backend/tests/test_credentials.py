import base64
import secrets
from io import BytesIO

from conftest import auth, login, register
from PIL import Image

from app.common import transaction


def test_private_photo(client, admin):
    _, owner, _ = admin
    _, h, _ = register(client, owner, "newbie")
    path = "/api/v1/me/photo"
    source = BytesIO()
    Image.new("RGB", (1000, 600)).save(source, format="PNG")
    payload = {"content": base64.b64encode(source.getvalue()).decode()}
    assert client.put(path, headers=h, json=payload).is_success
    assert client.get(path, headers=owner).status_code == 404
    assert Image.open(BytesIO(client.get(path, headers=h).content)).size == (512, 307)
    assert client.delete(path, headers=h).is_success
    assert client.put(path, headers=h, json={"content": "junk"}).status_code == 422


def test_change_password_and_rotate(client, admin):
    data, h, old = admin
    path = "/api/v1/auth/"
    body = dict(password=data["password"])
    replacement = client.post(path + "recovery-code/rotate", headers=h, json=body).json()[
        "recovery_code"
    ]
    assert old != replacement
    new = secrets.token_urlsafe()
    assert (
        client.post(
            path + "recover", json=dict(email=data["email"], recovery_code=old, new_password=new)
        ).status_code
        == 400
    )
    assert client.post(path + "password", headers=h, json=dict(**body, new_password=new)).is_success
    assert client.get(path + "sessions", headers=h).status_code == 401
    assert login(client, data).status_code == 401
    active = auth(login(client, dict(data, password=new)).json()["access_token"])
    assert client.get(path + "sessions", headers=active).is_success
    with transaction(client.app.state.engine) as db:
        assert db.run("UPDATE sessions SET expires_at=0 WHERE revoked_at IS NULL").rowcount == 1
    assert client.get(path + "sessions", headers=active).status_code == 401
