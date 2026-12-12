"""本のバージョンの記録と控えの API（#86・#148）。控えの先は手元の bare リポジトリにする。"""

import subprocess

import pytest

from textbook_creator.application.versioning import record_version
from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import NO_KEY, run_job


@pytest.fixture
def client(client):
    """仕事（202）を裏で動かすので、サーバーを起動したままにする（#269）。"""
    with client:
        yield client


def make_remote(tmp_path):
    bare = tmp_path / "backup.git"
    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(bare)],
        check=True,
        capture_output=True,
    )
    return bare


def remote_head(remote) -> str:
    return subprocess.run(
        ["git", "rev-parse", "main"], cwd=remote, check=True, capture_output=True, text=True
    ).stdout.strip()


def put_backup(client, book_id, headers, remote_url, etag=None):
    url = f"/api/v1/books/{book_id}/backup"
    etag = etag or client.get(url).headers["ETag"]
    return client.put(url, json={"remote_url": remote_url}, headers={**headers, "If-Match": etag})


def test_a_new_book_has_no_record_yet(client, library):
    book = library.create("本", simulate=True)
    assert client.get(f"/api/v1/books/{book.id}/versions").json() == {
        "items": [],
        "next_cursor": None,
    }
    backup = client.get(f"/api/v1/books/{book.id}/backup")
    assert backup.json()["remote_url"] == ""
    assert backup.headers["ETag"] == backup.json()["etag"]


def test_records_are_read_page_by_page(client, library):
    book = library.create("本", simulate=True)
    services = open_book(book.root)
    for number in range(5):
        (book.root / "note.md").write_text(f"{number}", encoding="utf-8")
        record_version(services, f"記録 {number}")
    url = f"/api/v1/books/{book.id}/versions"

    first = client.get(url, params={"limit": 2}).json()
    assert [entry["message"] for entry in first["items"]] == ["記録 4", "記録 3"]
    second = client.get(url, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert [entry["message"] for entry in second["items"]] == ["記録 2", "記録 1"]
    last = client.get(url, params={"limit": 2, "cursor": second["next_cursor"]}).json()
    assert [entry["message"] for entry in last["items"]] == [
        "これまでの本をバージョンの記録に入れる（記録 0）"
    ]
    assert last["next_cursor"] is None


def test_a_cursor_that_is_not_a_record_of_the_book_is_refused(client, library):
    book = library.create("本", simulate=True)
    unknown = ("0" * 40).encode().hex()
    response = client.get(f"/api/v1/books/{book.id}/versions", params={"cursor": unknown})
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_cursor"
    # git のオプションに見える値も、git に渡す前に断る
    option = b"--output=x".hex()
    response = client.get(f"/api/v1/books/{book.id}/versions", params={"cursor": option})
    assert response.status_code == 400


def test_setting_the_backup_records_the_book_and_pushes_it(client, headers, library, tmp_path):
    book = library.create("本", simulate=True)
    remote = make_remote(tmp_path)
    url = f"/api/v1/books/{book.id}/backup"
    etag = client.get(url).headers["ETag"]
    refused = client.put(
        url, json={"remote_url": f"file://{remote}"}, headers={**NO_KEY, "If-Match": etag}
    )
    assert refused.status_code == 401

    response = put_backup(client, book.id, headers, f"file://{remote}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["remote_url"] == f"file://{remote}"
    assert body["last_error"] is None and body["unpushed"] == 0
    assert response.headers["ETag"] == body["etag"] != etag
    entries = client.get(f"/api/v1/books/{book.id}/versions").json()["items"]
    assert [entry["message"] for entry in entries] == ["これまでの本をバージョンの記録に入れる"]
    assert remote_head(remote) == entries[0]["commit"]


def test_changing_the_backup_needs_the_current_etag(client, headers, library, tmp_path):
    book = library.create("本", simulate=True)
    url = f"/api/v1/books/{book.id}/backup"
    stale = client.get(url).headers["ETag"]
    put_backup(client, book.id, headers, f"file://{make_remote(tmp_path)}")

    without = client.put(url, json={"remote_url": ""}, headers=headers)
    assert without.status_code == 422
    old = put_backup(client, book.id, headers, "", etag=stale)
    assert old.status_code == 412
    assert old.json()["code"] == "precondition_failed"
    assert client.get(url).json()["remote_url"].startswith("file://")


def test_a_backup_url_that_breaks_the_rule_is_refused(client, headers, library):
    book = library.create("本", simulate=True)
    response = put_backup(client, book.id, headers, "not a url")
    assert response.status_code == 422
    assert response.json()["code"] == "validation_failed"


def test_push_retries_after_a_failure(client, headers, library, tmp_path):
    book = library.create("本", simulate=True)
    missing = tmp_path / "later.git"
    body = put_backup(client, book.id, headers, f"file://{missing}").json()
    assert body["last_error"]
    assert body["unpushed"] == 1

    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(missing)],
        check=True,
        capture_output=True,
    )
    assert client.post(f"/api/v1/books/{book.id}/backup:push", headers=NO_KEY).status_code == 401
    job = run_job(client, client.post(f"/api/v1/books/{book.id}/backup:push", headers=headers))
    assert job["kind"] == "backup_push"  # 送るのは仕事（202）にする（#269）
    pushed = client.get(f"/api/v1/books/{book.id}/backup").json()
    assert pushed["last_error"] is None and pushed["unpushed"] == 0
