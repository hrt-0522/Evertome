"""本のサイトを公開する API（#74）。公開用リポジトリは、手元に作った bare リポジトリにする。"""

import subprocess

import pytest

from textbook_creator.common.files import read_json


@pytest.fixture(autouse=True)
def git_identity(monkeypatch, tmp_path):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "テスト")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "test@example.com")


@pytest.fixture
def remote(tmp_path):
    bare = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(bare)],
        check=True,
        capture_output=True,
    )
    return bare


def book_with_site(library, name="DevOps"):
    book = library.create(name, simulate=True)
    book.paths.site_dir.mkdir(parents=True)
    (book.paths.site_dir / "index.html").write_text("目次", encoding="utf-8")
    return book


def git_files(remote, branch):
    return subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", branch],
        cwd=remote,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()


def test_settings_are_read_and_saved(client, headers, library):
    assert client.get("/api/v1/publish/settings").json() == {"repo_url": "", "site_url": ""}
    body = {"repo_url": "https://github.com/me/site.git", "site_url": "https://x.pages.dev"}
    assert client.post("/api/v1/publish/settings", json=body).status_code == 403
    response = client.post("/api/v1/publish/settings", json=body, headers=headers)
    assert response.status_code == 200, response.text
    assert client.get("/api/v1/publish/settings").json() == body
    assert read_json(library.books_dir / ".publish" / "settings.json") == body


def test_publish_slug_is_checked_and_shown_on_the_book(client, headers, library):
    first = book_with_site(library, "一冊目")
    second = book_with_site(library, "二冊目")
    url = f"/api/v1/books/{first.id}/settings/publish-slug"
    assert client.post(url, json={"slug": "devops"}).status_code == 403
    assert client.post(url, json={"slug": "DevOps"}, headers=headers).status_code == 400
    response = client.post(url, json={"slug": "devops"}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["book"]["publish_slug"] == "devops"
    taken = client.post(
        f"/api/v1/books/{second.id}/settings/publish-slug", json={"slug": "devops"}, headers=headers
    )
    assert taken.status_code == 409
    assert "一冊目" in taken.json()["detail"]
    missing = client.post(
        "/api/v1/books/ない本/settings/publish-slug", json={"slug": "x"}, headers=headers
    )
    assert missing.status_code == 404


def test_preview_then_production_push_to_their_own_branches(client, headers, library, remote):
    book = book_with_site(library)
    client.post(
        "/api/v1/publish/settings",
        json={"repo_url": str(remote), "site_url": "https://x.pages.dev"},
        headers=headers,
    )
    client.post(
        f"/api/v1/books/{book.id}/settings/publish-slug", json={"slug": "devops"}, headers=headers
    )
    url = f"/api/v1/books/{book.id}/publish"
    assert client.post(url, json={"target": "preview"}).status_code == 403

    preview = client.post(url, json={"target": "preview"}, headers=headers)
    assert preview.status_code == 200, preview.text
    assert preview.json()["branch"] == "preview"
    assert preview.json()["changed"] is True
    assert preview.json()["url"] == "https://preview.x.pages.dev/devops/"
    assert "devops/index.html" in git_files(remote, "preview")

    production = client.post(url, json={"target": "production"}, headers=headers)
    assert production.status_code == 200, production.text
    assert production.json()["branch"] == "main"
    assert production.json()["url"] == "https://x.pages.dev/devops/"
    assert "devops/index.html" in git_files(remote, "main")

    again = client.post(url, json={"target": "production"}, headers=headers)
    assert again.json()["changed"] is False


def test_publish_refuses_without_settings_slug_or_while_running(client, headers, library):
    book = book_with_site(library)
    url = f"/api/v1/books/{book.id}/publish"
    no_settings = client.post(url, json={"target": "production"}, headers=headers)
    assert no_settings.status_code == 400
    assert "リポジトリの URL" in no_settings.json()["detail"]

    client.post(
        "/api/v1/publish/settings",
        json={"repo_url": "https://example.com/r.git", "site_url": ""},
        headers=headers,
    )
    no_slug = client.post(url, json={"target": "production"}, headers=headers)
    assert no_slug.status_code == 400
    assert "公開用の名前" in no_slug.json()["detail"]

    client.post(
        f"/api/v1/books/{book.id}/settings/publish-slug", json={"slug": "devops"}, headers=headers
    )
    client.app.state.api.supervisor.save_state(book, desired="running")
    running = client.post(url, json={"target": "production"}, headers=headers)
    assert running.status_code == 409

    unknown = client.post(url, json={"target": "staging"}, headers=headers)
    assert unknown.status_code == 422


def test_a_git_failure_is_reported_as_it_is(client, headers, library, tmp_path):
    book = book_with_site(library)
    client.post(
        "/api/v1/publish/settings",
        json={"repo_url": str(tmp_path / "ない.git"), "site_url": ""},
        headers=headers,
    )
    client.post(
        f"/api/v1/books/{book.id}/settings/publish-slug", json={"slug": "devops"}, headers=headers
    )
    response = client.post(
        f"/api/v1/books/{book.id}/publish", json={"target": "production"}, headers=headers
    )
    assert response.status_code == 502
    assert "git clone" in response.json()["detail"]
