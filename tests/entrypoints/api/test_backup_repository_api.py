"""本を作ったら控えのリポジトリを作って送り先にする（#100）。

GitHub の代わりに、手元のフォルダに bare リポジトリを作る偽物（adapters/fake/backup.py）を使う。
"""

import subprocess

import pytest

from .conftest import NO_KEY, run_job


@pytest.fixture
def client(client):
    """仕事（202）を裏で動かすので、サーバーを起動したままにする（#269）。"""
    with client:
        yield client


def remote_head(remote) -> str:
    return subprocess.run(
        ["git", "rev-parse", "main"], cwd=remote, check=True, capture_output=True, text=True
    ).stdout.strip()


def test_a_new_book_gets_its_backup_repository(client, headers, backup_root):
    response = client.post(
        "/api/v1/books", json={"name": "DevOps 入門", "slug": "devops"}, headers=headers
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["book"]["publish_slug"] == "devops"
    assert body["backup_error"] is None

    remote = backup_root / "book-devops.git"
    backup = client.get(f"/api/v1/books/{body['book']['id']}/backup").json()
    assert backup["remote_url"] == f"file://{remote}"
    assert backup["unpushed"] == 0
    versions = client.get(f"/api/v1/books/{body['book']['id']}/versions").json()
    assert remote_head(remote) == versions["items"][0]["commit"]


def test_a_real_book_needs_its_english_name(client, headers, library):
    response = client.post("/api/v1/books", json={"name": "DevOps 入門"}, headers=headers)
    assert response.status_code == 422
    assert "英小文字" in response.json()["detail"]
    assert library.books() == []


def test_a_name_another_book_uses_is_refused_before_making_the_folder(client, headers, library):
    first = client.post("/api/v1/books", json={"name": "一冊目", "slug": "devops"}, headers=headers)
    assert first.status_code == 201, first.text
    second = client.post(
        "/api/v1/books", json={"name": "二冊目", "slug": "devops"}, headers=headers
    )
    assert second.status_code == 409
    assert [book.name for book in library.books()] == ["一冊目"]


def test_a_simulated_book_makes_no_repository(client, headers, backup_root):
    response = client.post(
        "/api/v1/books", json={"name": "試し", "simulate": True}, headers=headers
    )
    assert response.status_code == 201, response.text
    assert response.json()["backup_error"] is None
    assert not backup_root.exists() or not any(backup_root.iterdir())


def test_the_book_is_made_even_when_the_repository_is_not(client, headers, library, backup):
    backup.failure = "gh にログインしていません"
    response = client.post("/api/v1/books", json={"name": "本", "slug": "hon"}, headers=headers)
    assert response.status_code == 201, response.text
    assert "gh にログインしていません" in response.json()["backup_error"]
    assert [book.publish_slug for book in library.books()] == ["hon"]


def test_an_existing_book_can_make_its_repository_later(client, headers, library, backup_root):
    book = library.create("前からある本")
    url = f"/api/v1/books/{book.id}/backup:create-repository"
    etag = {"If-Match": client.get(f"/api/v1/books/{book.id}/backup").headers["ETag"]}
    missing_slug = client.post(url, headers={**headers, **etag})  # 公開用の名前がまだない
    assert missing_slug.status_code == 400
    assert missing_slug.json()["code"] == "publish_slug_missing"

    library.set_publish_slug(book, "old-book")
    assert client.post(url, headers={**NO_KEY, **etag}).status_code == 401
    assert client.post(url, headers=headers).status_code == 422  # If-Match がない
    # リポジトリを作って送るのは数十秒かかることがあるので、仕事（202）にする（#269）
    job = run_job(client, client.post(url, headers={**headers, **etag}))
    assert (job["kind"], job["result_url"]) == (
        "backup_repository",
        f"/api/v1/books/{book.id}/backup",
    )
    remote = backup_root / "book-old-book.git"
    assert client.get(f"/api/v1/books/{book.id}/backup").json()["remote_url"] == f"file://{remote}"
    newest = client.get(f"/api/v1/books/{book.id}/versions").json()["items"][0]
    assert remote_head(remote) == newest["commit"]


def test_a_failure_to_make_the_repository_is_reported(client, headers, library, backup):
    book = library.set_publish_slug(library.create("本"), "hon")
    backup.failure = "HTTP 401: Bad credentials"
    etag = client.get(f"/api/v1/books/{book.id}/backup").headers["ETag"]
    response = client.post(
        f"/api/v1/books/{book.id}/backup:create-repository",
        headers={**headers, "If-Match": etag},
    )
    job = run_job(client, response, succeeded=False)
    assert job["state"] == "failed"
    assert "控えのリポジトリを作れませんでした" in job["error"]
    assert "Bad credentials" in job["error"]


def test_making_the_repository_needs_the_current_etag(client, headers, library, backup_root):
    book = library.set_publish_slug(library.create("本"), "hon")
    stale = client.get(f"/api/v1/books/{book.id}/backup").headers["ETag"]
    client.app.state.api.services(book).versioning.set_remote(f"file://{backup_root}/other.git")
    response = client.post(
        f"/api/v1/books/{book.id}/backup:create-repository",
        headers={**headers, "If-Match": stale},
    )
    assert response.status_code == 412
    assert not (backup_root / "book-hon.git").exists()  # 作る前に断る
