"""画面の場所をふつうのパスにした（#353、ADR 0048）。

サーバーは、API と画面のファイル以外のパスに、画面の index.html を返す。
画面がパスを読んで、そのページを出す。API の知らない場所は、今までどおり 404 にする。
"""

import pytest

from .test_server_outdated import make_client

INDEX = "<!doctype html><html><body><div id='root'></div></body></html>"


@pytest.fixture
def screen_client(library, tmp_path):
    static_dir = tmp_path / "static"
    (static_dir / "assets").mkdir(parents=True)
    (static_dir / "index.html").write_text(INDEX, encoding="utf-8")
    (static_dir / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    return make_client(library, static_dir=static_dir)


@pytest.mark.parametrize(
    "path",
    [
        "/books",
        "/books/ai-ml-intro",
        "/books/ai-ml-intro/requirements",
        "/books/ai-ml-intro/runs/20261211-150441-revise-3d59/trace",
        "/books/%E6%9C%AC/revisions",
        "/status",
    ],
)
def test_screen_paths_return_the_screen(screen_client, path):
    response = screen_client.get(path)
    assert response.status_code == 200
    assert response.text == INDEX
    assert response.headers["cache-control"] == "no-store"


def test_unknown_api_paths_stay_404(screen_client):
    response = screen_client.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")


def test_missing_assets_stay_404(screen_client):
    assert screen_client.get("/assets/app.js").status_code == 200
    assert screen_client.get("/assets/missing.js").status_code == 404


def test_writing_to_a_screen_path_is_not_allowed(screen_client):
    assert screen_client.post("/books/ai-ml-intro").status_code == 405


def test_other_methods_on_api_paths_stay_405(screen_client):
    # POST だけの操作に GET しても、画面を返さず 405（契約テストの ST204）
    assert screen_client.get("/api/v1/session:local").status_code == 405
