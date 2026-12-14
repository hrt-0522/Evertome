"""アプリのログイン（#148 で /agent-login に）：トークンを入れる・消す。値は返さない。"""

from evertome.generation.adapters.claude.login import AppLogin

from .conftest import NO_KEY

TOKEN = "sk-ant-oat01-secret"
URL = "/api/v1/agent-login"


def test_token_is_saved_without_being_shown(client, headers):
    assert client.get(URL).json()["state"] == "missing"
    assert client.put(URL, json={"token": TOKEN}, headers=NO_KEY).status_code == 401
    response = client.put(URL, json={"token": TOKEN}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["state"] == "ok"
    assert TOKEN not in response.text
    assert TOKEN not in client.get(URL).text
    assert AppLogin().token() == TOKEN

    assert client.delete(URL, headers=headers).json()["state"] == "missing"
    assert AppLogin().token() is None


def test_api_keys_are_refused(client, headers):
    response = client.put(URL, json={"token": "sk-ant-api03-x"}, headers=headers)
    assert response.status_code == 422
    assert "API キー" in response.json()["detail"]  # 画面に出す一言に、なぜ断ったかを書く
    spaced = client.put(URL, json={"token": "sk-ant-oat01 x"}, headers=headers)
    assert spaced.status_code == 422
    assert "空白" in spaced.json()["detail"]


def test_surrounding_whitespace_is_trimmed(client, headers):
    response = client.put(URL, json={"token": f"  {TOKEN}\n"}, headers=headers)
    assert response.status_code == 200, response.text
    assert AppLogin().token() == TOKEN


def test_verify_needs_a_token_first(client, headers):
    response = client.post(f"{URL}:verify", headers=headers)
    assert response.status_code == 409
    assert response.json()["code"] == "login_token_missing"
