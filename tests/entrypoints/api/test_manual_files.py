"""同梱の使い方のファイルを、画面が読めるようにサーバーが出す（#487、ADR 0089）。"""


def test_manual_pages_and_photos_are_served(client):
    page = client.get("/manual/index.md", headers={"Authorization": ""})
    assert page.status_code == 200
    assert page.text.startswith("# ")
    assert "getting-started/tutorial.md" in page.text
    photo = client.get("/manual/images/overview.png", headers={"Authorization": ""})
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/png"


OUTSIDE = ("/manual/../__init__.py", "/manual/%2e%2e/__init__.py", "/manual/..%2f__init__.py")


def test_only_the_manual_folder_is_served(client):
    for outside in OUTSIDE:
        response = client.get(outside)
        # 外のファイルは出さない（.. を先に縮めたパスは画面の場所として index.html が返る）
        assert response.status_code == 404 or "text/html" in response.headers["content-type"]
        assert "import" not in response.text
    assert client.get("/manual/no-such-page.md").status_code == 404
