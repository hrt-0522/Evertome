"""本のバージョンの記録の API（#86）。控えの先は、手元に作った bare リポジトリにする。"""

import subprocess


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


def test_a_new_book_has_no_record_yet(client, library):
    book = library.create("本", simulate=True)
    body = client.get(f"/api/v1/books/{book.id}/versions").json()
    assert body["entries"] == []
    assert body["backup"]["remote_url"] == ""


def test_setting_the_backup_records_the_book_and_pushes_it(client, headers, library, tmp_path):
    book = library.create("本", simulate=True)
    remote = make_remote(tmp_path)
    url = f"/api/v1/books/{book.id}/versions/backup"
    assert client.post(url, json={"remote_url": f"file://{remote}"}).status_code == 403

    response = client.post(url, json={"remote_url": f"file://{remote}"}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    messages = [entry["message"] for entry in body["entries"]]
    assert messages == ["これまでの本をバージョンの記録に入れる"]
    assert body["backup"]["remote_url"] == f"file://{remote}"
    assert body["backup"]["last_error"] is None and body["backup"]["unpushed"] == 0
    assert remote_head(remote) == body["entries"][0]["commit"]


def test_a_backup_url_that_breaks_the_rule_is_refused(client, headers, library):
    book = library.create("本", simulate=True)
    response = client.post(
        f"/api/v1/books/{book.id}/versions/backup",
        json={"remote_url": "not a url"},
        headers=headers,
    )
    assert response.status_code == 400
    assert "github.com" in response.json()["detail"]


def test_push_retries_after_a_failure(client, headers, library, tmp_path):
    book = library.create("本", simulate=True)
    missing = tmp_path / "later.git"
    body = client.post(
        f"/api/v1/books/{book.id}/versions/backup",
        json={"remote_url": f"file://{missing}"},
        headers=headers,
    ).json()
    assert body["backup"]["last_error"]
    assert body["backup"]["unpushed"] == 1

    subprocess.run(
        ["git", "init", "--bare", "--initial-branch=main", str(missing)],
        check=True,
        capture_output=True,
    )
    pushed = client.post(f"/api/v1/books/{book.id}/versions/push", headers=headers).json()
    assert pushed["backup"]["last_error"] is None and pushed["backup"]["unpushed"] == 0
