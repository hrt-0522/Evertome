"""本を作ったら控えのリポジトリを作って送り先にする（#100）。

GitHub の代わりに、手元のフォルダに bare リポジトリを作る偽物（adapters/fake/backup.py）を使う。
"""

import subprocess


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
    history = client.get(f"/api/v1/books/{body['book']['id']}/versions").json()
    assert history["backup"]["remote_url"] == f"file://{remote}"
    assert history["backup"]["unpushed"] == 0
    assert remote_head(remote) == history["entries"][0]["commit"]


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
    url = f"/api/v1/books/{book.id}/versions/backup-repository"
    assert client.post(url, headers=headers).status_code == 400  # 公開用の名前がまだない

    library.set_publish_slug(book, "old-book")
    assert client.post(url).status_code == 403
    response = client.post(url, headers=headers)
    assert response.status_code == 200, response.text
    remote = backup_root / "book-old-book.git"
    assert response.json()["backup"]["remote_url"] == f"file://{remote}"
    assert remote_head(remote) == response.json()["entries"][0]["commit"]


def test_a_failure_to_make_the_repository_is_reported(client, headers, library, backup):
    book = library.set_publish_slug(library.create("本"), "hon")
    backup.failure = "HTTP 401: Bad credentials"
    response = client.post(f"/api/v1/books/{book.id}/versions/backup-repository", headers=headers)
    assert response.status_code == 502
    assert "Bad credentials" in response.json()["detail"]
