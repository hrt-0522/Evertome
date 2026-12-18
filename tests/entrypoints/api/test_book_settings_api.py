"""本ごとの設定（#144）：コードの検証（#68）・取りに行ってよい場所（#91）・自動で直すか・公開用の名前（#74）。"""

from evertome.common.files import read_json

from .conftest import NO_KEY, patch_settings


def test_settings_have_defaults_and_an_etag(client, library):
    book = library.create("本", simulate=True)
    response = client.get(f"/api/v1/books/{book.id}/settings")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "verify_code": False,
        "sources": None,
        "verify_domains": [],
        "auto_revise": True,
        "publish_slug": "",
        "etag": response.headers["ETag"],
    }
    assert client.get(f"/api/v1/books/{book.id}").json()["settings"] == body


def test_verify_code_can_be_turned_on(client, library, headers):
    book = library.create("検証する本", simulate=True)
    url = f"/api/v1/books/{book.id}/settings"
    assert client.patch(url, json={"verify_code": True}, headers=NO_KEY).status_code == 401
    response = patch_settings(client, book.id, headers, verify_code=True)
    assert response.status_code == 200, response.text
    assert response.json()["verify_code"] is True
    assert read_json(book.paths.meta_path)["verify_code"] is True


def test_verify_domains_are_checked_before_anything_changes(client, library, headers):
    book = library.create("データを取る本", simulate=True)
    response = patch_settings(client, book.id, headers, verify_domains=["www.aozora.gr.jp"])
    assert response.status_code == 200, response.text
    assert response.json()["verify_domains"] == ["www.aozora.gr.jp"]
    # 1 つでも誤りがあれば、一緒に送ったほかの設定も変えない
    wrong = patch_settings(
        client, book.id, headers, verify_code=True, verify_domains=["https://example.com/a"]
    )
    # 書き方の誤りは API の約束（パターン）で断る
    assert (wrong.status_code, wrong.json()["code"]) == (422, "validation_failed")
    assert "verify_domains の 1 つ目：書き方が正しくありません" in wrong.json()["detail"]
    meta = read_json(book.paths.meta_path)
    assert meta["verify_domains"] == ["www.aozora.gr.jp"]
    assert "verify_code" not in meta


def test_auto_revise_can_be_turned_off_and_other_fields_stay(client, library, headers):
    book = library.create("本", simulate=True)
    response = patch_settings(client, book.id, headers, auto_revise=False)
    assert response.json()["auto_revise"] is False
    meta = read_json(book.paths.meta_path)
    assert meta["auto_revise"] is False and "name" in meta


def test_publish_slug_is_checked_and_shown_on_the_book(client, library, headers):
    first = library.create("一冊目", simulate=True)
    second = library.create("二冊目", simulate=True)
    bad = patch_settings(client, first.id, headers, publish_slug="DevOps")
    assert (bad.status_code, bad.json()["code"]) == (422, "validation_failed")
    response = patch_settings(client, first.id, headers, publish_slug="devops")
    assert response.status_code == 200, response.text
    assert client.get(f"/api/v1/books/{first.id}").json()["book"]["publish_slug"] == "devops"
    taken = patch_settings(client, second.id, headers, publish_slug="devops")
    assert (taken.status_code, taken.json()["code"]) == (409, "slug_taken")
    assert "一冊目" in taken.json()["detail"]


def test_settings_need_the_current_etag(client, library, headers):
    book = library.create("本", simulate=True)
    url = f"/api/v1/books/{book.id}/settings"
    missing = client.patch(url, json={"verify_code": True}, headers=headers)
    assert missing.status_code == 422
    old = client.get(url).headers["ETag"]
    patch_settings(client, book.id, headers, verify_code=True)
    stale = client.patch(url, json={"verify_code": False}, headers={**headers, "If-Match": old})
    assert stale.status_code == 412
    assert read_json(book.paths.meta_path)["verify_code"] is True


def test_unknown_settings_are_refused(client, library, headers):
    book = library.create("本", simulate=True)
    response = patch_settings(client, book.id, headers, verify_cod=True)
    assert (response.status_code, response.json()["code"]) == (422, "validation_failed")


def test_sources_roundtrip(client, headers, library):
    url = "/api/v1/books"
    created = client.post(
        url, json={"name": "限定", "simulate": True, "sources": {}}, headers=headers
    )
    assert created.status_code == 201, created.text
    book = created.json()["book"]["id"]
    assert client.get(f"{url}/{book}/settings").json()["sources"] == {"routes": []}
    routes = [{"kind": "web", "target": "docs.example.com", "mode": "host"}]
    assert patch_settings(client, book, headers, sources={"routes": routes}).status_code == 200
    assert (
        client.get(f"{url}/{book}/settings").json()["sources"]["routes"][0]["target"]
        == "docs.example.com"
    )
    for route in (
        {"kind": "rag", "target": "secret"},
        {"kind": "web", "target": "https://a/b?token=x"},
    ):
        assert patch_settings(client, book, headers, sources={"routes": [route]}).status_code == 400
    assert patch_settings(client, book, headers, verify_code=True).status_code == 400
