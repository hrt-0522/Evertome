"""修正項目の API：一覧（区切り）・1 つを見る・手で足す・直す（中身と状態、If-Match）・
機械の検査から取り込む。"""

import pytest
from book_fixtures import write_two_chapter_book

from .conftest import NO_KEY, run_job


@pytest.fixture
def client(client):
    """仕事（202）を裏で動かすので、サーバーを起動したままにする（#269）。"""
    with client:
        yield client


def make_book(library) -> str:
    book = library.create("修正の本")
    write_two_chapter_book(book.root)
    return book.id


def test_add_and_list_revisions(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/revisions"
    state = client.get(base).json()
    assert (state["items"], state["next_cursor"]) == ([], None)
    assert [page["id"] for page in state["pages"]] == ["index", "ch01", "ch02", "appA"]

    added = client.post(
        base,
        json={"pages": ["ch01"], "problem": "1.1 が短い", "request": "例を足す"},
        headers=headers,
    )
    assert added.status_code == 201, added.text
    item = added.json()
    assert (item["id"], item["status"], item["source_label"]) == ("r0001", "accepted", "あなた")
    assert added.headers["Location"] == f"{base}/r0001"
    assert added.headers["ETag"] == item["etag"]
    assert client.get(f"/api/v1/books/{book_id}").json()["revisions"]["counts"]["accepted"] == 1
    read = client.get(f"{base}/r0001")
    assert (read.json(), read.headers["ETag"]) == (item, item["etag"])

    unknown = client.post(base, json={"pages": ["ch99"], "problem": "x"}, headers=headers)
    assert (unknown.status_code, unknown.json()["code"]) == (400, "invalid_revision")
    # 空白だけの問題・ページなし・知らない項目は、中まで届かずに 422
    for body in (
        {"pages": ["ch01"], "problem": " "},
        {"pages": [], "problem": "x"},
        {"pages": ["ch01"], "problem": "x", "status": "fixed"},
    ):
        assert client.post(base, json=body, headers=headers).status_code == 422, body
    assert client.get(f"{base}/r9999").json()["code"] == "revision_missing"


def test_list_is_paged_in_id_order_with_counts_of_the_whole_book(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    for number in range(3):
        client.post(base, json={"pages": ["ch01"], "problem": f"問題 {number}"}, headers=headers)
    first = client.get(f"{base}?limit=2").json()
    assert [item["id"] for item in first["items"]] == ["r0001", "r0002"]
    assert first["counts"]["accepted"] == 3
    rest = client.get(f"{base}?limit=2&cursor={first['next_cursor']}").json()
    assert ([item["id"] for item in rest["items"]], rest["next_cursor"]) == (["r0003"], None)


def test_import_checks_then_update_with_if_match(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    # 機械の検査は全章を読むので、仕事（202）にする（#269）。足した数は仕事の summary に出る
    job = run_job(client, client.post(f"{base}:import-checks", headers=headers))
    assert (job["kind"], job["result_url"]) == ("check_import", base)
    assert job["summary"] == "機械の検査の誤りを、採用の修正項目として 2 件足しました"
    items = client.get(base).json()["items"]
    # 機械の検査で見つかったものは、人に聞かずに採用になる
    assert len(items) == 2 and {item["status"] for item in items} == {"accepted"}
    again = run_job(client, client.post(f"{base}:import-checks", headers=headers))
    assert again["summary"] == "機械の検査で、新しく足す誤りはありませんでした"

    first, second = items
    url = f"{base}/{first['id']}"
    # If-Match がなければ 422、古ければ 412（何も変えない）
    assert client.patch(url, json={"status": "candidate"}, headers=headers).status_code == 422
    back = client.patch(
        url, json={"status": "candidate"}, headers={**headers, "If-Match": first["etag"]}
    )
    assert back.status_code == 200, back.text
    assert back.json()["status"] == "candidate"
    assert back.headers["ETag"] == back.json()["etag"] != first["etag"]
    stale = client.patch(
        url, json={"status": "declined"}, headers={**headers, "If-Match": first["etag"]}
    )
    assert (stale.status_code, stale.json()["code"]) == (412, "precondition_failed")
    assert client.get(url).json()["status"] == "candidate"

    current = {**headers, "If-Match": back.json()["etag"]}
    # 人が付けられない状態は 422、今の状態から移れない先は 400
    assert client.patch(url, json={"status": "fixed"}, headers=current).status_code == 422
    assert client.patch(f"{base}/r9999", json={}, headers=current).status_code == 404

    edited = client.patch(
        f"{base}/{second['id']}",
        json={"request": "そろえる", "status": "declined", "note": "今回は見送る"},
        headers={**headers, "If-Match": second["etag"]},
    ).json()
    assert (edited["request"], edited["status"]) == ("そろえる", "declined")
    refused = client.patch(
        f"{base}/{second['id']}",
        json={"status": "accepted"},
        headers={**headers, "If-Match": edited["etag"]},
    )
    assert (refused.status_code, refused.json()["code"]) == (400, "invalid_revision")
    assert client.get(base).json()["counts"]["declined"] == 1


def test_revision_operations_need_a_key(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/revisions"
    response = client.post(base, json={"pages": ["ch01"], "problem": "x"}, headers=NO_KEY)
    assert response.status_code == 401
    assert client.post(f"{base}:import-checks", headers=NO_KEY).status_code == 401
    assert client.get(base).json()["items"] == []


def test_human_statuses_in_the_contract_match_the_domain():
    from typing import get_args

    from textbook_creator.domain.revisions import ALLOWED_BY_HUMAN
    from textbook_creator.entrypoints.api.schemas.revisions import HumanStatus

    assert set(get_args(HumanStatus)) == set().union(*ALLOWED_BY_HUMAN.values())
