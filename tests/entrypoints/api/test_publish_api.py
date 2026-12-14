"""本のサイトを公開する API（#74）。公開用リポジトリは、手元に作った bare リポジトリにする。

出す先は Reading Room（#416）。その手元の写しは作り物で、reading-room deploy も作り物
（tests/reading_room_fakes.py）が、望む状態に書いたリリースを公開用リポジトリに置く。
"""

import subprocess

import pytest

from evertome.common.files import read_json

from .conftest import NO_KEY, patch_settings, run_job

pytestmark = pytest.mark.usefixtures("git_identity", "reading_room")


SETTINGS = "/api/v1/publish-settings"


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
    """設計書と原稿があり、書き出しも済んだ本（公開は本のバージョンから作り直す。#318）。"""
    from book_fixtures import write_two_chapter_book

    book = library.create(name, simulate=True)
    write_two_chapter_book(book.root)
    book.paths.site_dir.mkdir(parents=True, exist_ok=True)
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


def save_settings(client, headers, repo_url, site_url=""):
    """公開の設定を、今の etag を付けて置き換える。"""
    etag = client.get(SETTINGS).headers["ETag"]
    return client.put(
        SETTINGS,
        json={"repo_url": repo_url, "site_url": site_url},
        headers={**headers, "If-Match": etag},
    )


def test_settings_are_read_and_saved(client, headers, library):
    read = client.get(SETTINGS)
    assert read.json() == {"repo_url": "", "site_url": "", "etag": read.headers["ETag"]}
    body = {"repo_url": "https://github.com/me/site.git", "site_url": "https://x.pages.dev"}
    etag = read.headers["ETag"]
    assert client.put(SETTINGS, json=body, headers={**NO_KEY, "If-Match": etag}).status_code == 401
    response = client.put(SETTINGS, json=body, headers={**headers, "If-Match": etag})
    assert response.status_code == 200, response.text
    assert response.headers["ETag"] == response.json()["etag"] != etag
    saved = client.get(SETTINGS).json()
    assert {key: saved[key] for key in body} == body
    assert read_json(library.books_dir / ".publish" / "settings.json") == body


def test_settings_need_the_current_etag(client, headers):
    stale = client.get(SETTINGS).headers["ETag"]
    save_settings(client, headers, "https://github.com/me/site.git")
    body = {"repo_url": "https://github.com/me/other.git"}
    assert client.put(SETTINGS, json=body, headers=headers).status_code == 422
    old = client.put(SETTINGS, json=body, headers={**headers, "If-Match": stale})
    assert old.status_code == 412
    assert old.json()["code"] == "precondition_failed"
    assert client.get(SETTINGS).json()["repo_url"] == "https://github.com/me/site.git"


def test_preview_then_production_push_to_their_own_branches(client, headers, library, remote):
    book = book_with_site(library)
    save_settings(client, headers, str(remote), "https://x.pages.dev")
    patch_settings(client, book.id, headers, publish_slug="devops")
    url = f"/api/v1/books/{book.id}:publish"
    assert client.post(url, json={"target": "preview"}, headers=NO_KEY).status_code == 401

    # 公開は git の clone・push を待つので、仕事（202）にして裏で動かす（#269）
    preview_job = run_job(client, client.post(url, json={"target": "preview"}, headers=headers))
    assert preview_job["kind"] == "publish"
    assert preview_job["result_url"] == f"/api/v1/books/{book.id}/deployments"
    assert "テスト公開しました" in preview_job["summary"]
    assert "https://preview.x.pages.dev/devops/" in preview_job["summary"]
    assert "devops/index.html" in git_files(remote, "preview")
    preview = latest_deployment(client, book.id)
    assert (preview["environment"], preview["changed"]) == ("preview", True)

    production_job = run_job(
        client, client.post(url, json={"target": "production"}, headers=headers)
    )
    assert "https://x.pages.dev/devops/" in production_job["summary"]
    assert "devops/index.html" in git_files(remote, "main")

    # 公開は、テスト公開に出したリリースを作り直さずに上げる（#319）
    production = latest_deployment(client, book.id)
    assert production["action"] == "promote"
    assert production["release_id"] == preview["release_id"]

    again = run_job(client, client.post(url, json={"target": "production"}, headers=headers))
    assert "何もしませんでした" in again["summary"]
    assert latest_deployment(client, book.id)["changed"] is False


def latest_deployment(client, book_id: str) -> dict:
    return client.get(f"/api/v1/books/{book_id}/deployments").json()["history"][0]


def test_production_without_a_preview_is_refused(client, headers, library, remote):
    book = book_with_site(library)
    save_settings(client, headers, str(remote), "")
    patch_settings(client, book.id, headers, publish_slug="devops")
    response = client.post(
        f"/api/v1/books/{book.id}:publish", json={"target": "production"}, headers=headers
    )
    assert response.status_code == 400
    assert "先に「テスト公開」" in response.json()["detail"]


def test_deployments_and_roll_back(client, headers, library, remote):
    book = book_with_site(library)
    deployments = f"/api/v1/books/{book.id}/deployments"
    empty = client.get(deployments).json()
    assert empty["history"] == []
    assert [item["current"] for item in empty["environments"]] == [None, None]

    save_settings(client, headers, str(remote), "")
    patch_settings(client, book.id, headers, publish_slug="devops")
    url = f"/api/v1/books/{book.id}:publish"
    run_job(client, client.post(url, json={"target": "preview"}, headers=headers))
    first = latest_deployment(client, book.id)
    draft = book.paths.draft_path("ch01")
    draft.write_text(draft.read_text(encoding="utf-8") + "\n\n直した段落", encoding="utf-8")
    run_job(client, client.post(url, json={"target": "preview"}, headers=headers))
    second = latest_deployment(client, book.id)
    assert first["release_id"] != second["release_id"]

    view = client.get(deployments).json()
    preview = next(item for item in view["environments"] if item["target"] == "preview")
    assert preview["current"]["release_id"] == second["release_id"]
    assert [item["release_id"] for item in preview["rollback_candidates"]] == [first["release_id"]]

    rollback = f"/api/v1/books/{book.id}:rollback"
    body = {"target": "preview", "release_id": first["release_id"]}
    assert client.post(rollback, json=body, headers=NO_KEY).status_code == 401
    rolled = run_job(client, client.post(rollback, json=body, headers=headers))
    assert (rolled["kind"], "テスト公開を戻しました" in rolled["summary"]) == ("rollback", True)
    latest = latest_deployment(client, book.id)
    assert (latest["action"], latest["release_id"]) == ("rollback", first["release_id"])
    never = client.post(
        rollback, json={"target": "production", "release_id": first["release_id"]}, headers=headers
    )
    assert never.status_code == 400
    assert "出したことがない" in never.json()["detail"]
    odd = client.post(rollback, json={"target": "preview", "release_id": "../x"}, headers=headers)
    assert odd.status_code == 422


def test_publish_refuses_without_settings_or_slug(client, headers, library):
    book = book_with_site(library)
    url = f"/api/v1/books/{book.id}:publish"
    no_settings = client.post(url, json={"target": "production"}, headers=headers)
    assert no_settings.status_code == 400
    assert no_settings.json()["code"] == "publish_not_ready"
    assert "リポジトリの URL" in no_settings.json()["detail"]

    save_settings(client, headers, "https://example.com/r.git", "")
    no_slug = client.post(url, json={"target": "production"}, headers=headers)
    assert no_slug.status_code == 400
    assert "公開用の名前" in no_slug.json()["detail"]

    unknown = client.post(url, json={"target": "staging"}, headers=headers)
    assert unknown.status_code == 422


def test_a_git_failure_is_reported_as_it_is(client, headers, library, tmp_path):
    book = book_with_site(library)
    save_settings(client, headers, str(tmp_path / "ない.git"), "")
    patch_settings(client, book.id, headers, publish_slug="devops")
    response = client.post(
        f"/api/v1/books/{book.id}:publish", json={"target": "preview"}, headers=headers
    )
    job = run_job(client, response, succeeded=False)
    assert job["state"] == "failed"
    assert "公開に失敗しました" in job["error"] and "git clone" in job["error"]


def test_sending_the_same_publish_twice_returns_the_same_job(client, headers, library, remote):
    """利用者が押し直しても、同じ Idempotency-Key なら同じ仕事を返す（#269）。"""
    book = book_with_site(library)
    save_settings(client, headers, str(remote), "")
    patch_settings(client, book.id, headers, publish_slug="devops")
    url = f"/api/v1/books/{book.id}:publish"
    keyed = {**headers, "Idempotency-Key": "publish-0001"}
    first = client.post(url, json={"target": "preview"}, headers=keyed)
    run_job(client, first)
    again = client.post(url, json={"target": "preview"}, headers=keyed)
    assert again.status_code == 202
    assert again.json()["id"] == first.json()["id"]
    assert len(client.get(f"/api/v1/books/{book.id}/deployments").json()["history"]) == 1


def test_an_experiment_book_is_never_published(client, headers, library, remote):
    """モデルを比べるための実験の本は、テスト公開も公開もしない（#522、ADR 0096）。"""
    from book_fixtures import write_two_chapter_book

    book = library.create("比べる本", simulate=True, experiment=True, model_lineup="writers-haiku")
    write_two_chapter_book(book.root)
    book.paths.site_dir.mkdir(parents=True, exist_ok=True)
    (book.paths.site_dir / "index.html").write_text("目次", encoding="utf-8")
    save_settings(client, headers, str(remote), "https://x.pages.dev")
    patch_settings(client, book.id, headers, publish_slug="compare")
    url = f"/api/v1/books/{book.id}:publish"
    for target in ("preview", "production"):
        refused = client.post(url, json={"target": target}, headers=headers)
        assert refused.status_code == 400, refused.text
        assert refused.json()["code"] == "publish_not_ready"
        assert "実験の本" in refused.json()["detail"]
