"""修正項目の API：一覧・手で足す・採用と見送り・書き直し・機械の検査から取り込む。"""

from book_fixtures import write_two_chapter_book


def make_book(library) -> str:
    book = library.create("修正の本")
    write_two_chapter_book(book.root)
    return book.id


def test_add_and_list_revisions(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    state = client.get(base).json()
    assert state["items"] == []
    assert [page["id"] for page in state["pages"]] == ["index", "ch01", "ch02", "appA"]

    added = client.post(
        base,
        json={"pages": ["ch01"], "problem": "1.1 が短い", "request": "例を足す"},
        headers=headers,
    )
    assert added.status_code == 200, added.text
    item = added.json()["items"][0]
    assert (item["id"], item["status"], item["source_label"]) == ("r0001", "accepted", "あなた")
    assert (
        client.get(f"/api/v1/books/{library.books()[0].id}").json()["revisions"]["counts"][
            "accepted"
        ]
        == 1
    )

    unknown = client.post(base, json={"pages": ["ch99"], "problem": "x"}, headers=headers)
    assert unknown.status_code == 400
    empty = client.post(base, json={"pages": ["ch01"], "problem": " "}, headers=headers)
    assert empty.status_code == 400


def test_import_checks_then_accept_decline_and_edit(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    imported = client.post(f"{base}/import-checks", headers=headers).json()
    assert imported["added"] == 2
    # 機械の検査で見つかったものは、人に聞かずに採用になる
    assert {item["status"] for item in imported["items"]} == {"accepted"}
    again = client.post(f"{base}/import-checks", headers=headers).json()
    assert again["added"] == 0

    first, second = imported["items"]
    back = client.post(
        f"{base}/{first['id']}/status", json={"status": "candidate"}, headers=headers
    )
    assert back.json()["items"][0]["status"] == "candidate"
    refused = client.post(f"{base}/{first['id']}/status", json={"status": "fixed"}, headers=headers)
    assert refused.status_code == 400
    missing = client.post(f"{base}/r9999/status", json={"status": "accepted"}, headers=headers)
    assert missing.status_code == 404

    edited = client.put(f"{base}/{second['id']}", json={"request": "そろえる"}, headers=headers)
    assert edited.json()["items"][1]["request"] == "そろえる"
    declined = client.post(
        f"{base}/{second['id']}/status", json={"status": "declined"}, headers=headers
    )
    assert declined.json()["counts"]["declined"] == 1


def test_revision_operations_need_the_token(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    response = client.post(base, json={"pages": ["ch01"], "problem": "x"})
    assert response.status_code == 403
    assert client.get(base).json()["items"] == []


def test_auto_revise_can_be_turned_off_per_book(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/revisions"
    assert client.get(base).json()["auto_revise"] is True
    turned_off = client.post(f"{base}/auto", json={"enabled": False}, headers=headers)
    assert turned_off.json()["auto_revise"] is False
    meta = library.get(book_id).paths.meta_path.read_text(encoding="utf-8")
    assert '"auto_revise": false' in meta and '"name"' in meta  # ほかの項目は残る
