"""アプリのログイン：トークンを入れる・消す。値は画面に返さない。"""

from textbook_creator.adapters.claude.login import AppLogin

TOKEN = "sk-ant-oat01-secret"


def test_token_is_saved_without_being_shown(client, headers):
    assert client.get("/api/v1/login").json()["state"] == "missing"
    assert client.post("/api/v1/login", json={"token": TOKEN}).status_code == 403
    response = client.post("/api/v1/login", json={"token": TOKEN}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "ok"
    assert TOKEN not in response.text
    assert TOKEN not in client.get("/api/v1/login").text
    assert AppLogin().token() == TOKEN

    assert client.delete("/api/v1/login", headers=headers).json()["state"] == "missing"
    assert AppLogin().token() is None


def test_api_keys_are_refused(client, headers):
    response = client.post("/api/v1/login", json={"token": "sk-ant-api03-x"}, headers=headers)
    assert response.status_code == 400
    assert "API キー" in response.json()["detail"]


def test_verify_needs_a_token_first(client, headers):
    assert client.post("/api/v1/login/verify", headers=headers).status_code == 400
