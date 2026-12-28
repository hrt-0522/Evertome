"""決めごと台帳の API：一覧（区切り）・1 つを見る・承認・却下・書き換え・値の置き換え。

1 つの決めごとを変える操作は If-Match が要る。
"""

from book_fixtures import write_text

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.domain.ledger import LedgerCandidate, LedgerEntry

from .conftest import NO_KEY, run_job


def candidate(subject: str, value: str, avoid: list[str]) -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid, basis="")


def make_book(library) -> str:
    book = library.create("台帳の本")
    ledger = open_book(book.paths.root).ledger
    ledger.save(
        [
            LedgerEntry(
                kind="用語", subject="tool", value="ツール", avoid=[], basis="", decided_in="計画"
            )
        ]
    )
    ledger.merge(
        "仕上げ",
        [candidate("序数", "1 つ目", ["一つ目"]), candidate("tool", "道具", [])],
        status="candidate",
    )
    return book.id


def with_etag(headers: dict[str, str], entry: dict) -> dict[str, str]:
    return {**headers, "If-Match": entry["etag"]}


def test_candidates_are_listed_and_approved_or_rejected_by_a_person(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/ledger/entries"
    state = client.get(base).json()
    # 決定と矛盾する候補（tool を「道具」にする）も候補に入り、矛盾する決定が添えられる
    assert state["counts"] == {"decided": 1, "candidate": 2, "rejected": 0}
    assert [entry["id"] for entry in state["items"]] == ["L001", "L002", "L003"]
    tool = next(entry for entry in state["items"] if entry["value"] == "道具")
    assert [conflict["id"] for conflict in tool["conflicts"]] == ["L001"]
    rejected = client.post(f"{base}/{tool['id']}:reject", headers=with_etag(headers, tool))
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "rejected"
    entry = next(entry for entry in state["items"] if entry["subject"] == "序数")
    url = f"{base}/{entry['id']}"

    # 書き換えと承認は、トークンがなければ断る。If-Match がなければ 422
    assert client.post(f"{url}:approve", json={}, headers=NO_KEY).status_code == 401
    assert client.post(f"{url}:approve", json={}, headers=headers).status_code == 422

    edited = client.patch(url, json={"avoid": []}, headers=with_etag(headers, entry))
    assert edited.status_code == 200, edited.text
    assert edited.json()["avoid"] == [] and edited.headers["ETag"] == edited.json()["etag"]
    # 書き換える前の印では、承認できない（何も変えない）
    stale = client.post(f"{url}:approve", json={}, headers=with_etag(headers, entry))
    assert (stale.status_code, stale.json()["code"]) == (412, "precondition_failed")
    approved = client.post(f"{url}:approve", json={}, headers=with_etag(headers, edited.json()))
    assert approved.status_code == 200, approved.text
    assert approved.json()["entry"]["status"] == "decided"
    assert approved.json()["revisions_added"] == 0  # 原稿がないので、直す修正項目はできない
    assert client.get(base).json()["counts"] == {"decided": 2, "candidate": 0, "rejected": 1}
    assert [
        entry.value for entry in open_book(library.get(book_id).paths.root).ledger.entries()
    ] == ["ツール", "1 つ目"]

    # もう候補ではないものは、承認も却下もできない
    current = with_etag(headers, approved.json()["entry"])
    refused = client.post(f"{url}:reject", headers=current)
    assert (refused.status_code, refused.json()["code"]) == (400, "invalid_ledger_change")
    missing = client.post(f"{base}/L999:approve", json={}, headers=current)
    assert (missing.status_code, missing.json()["code"]) == (404, "ledger_entry_missing")
    assert client.get(f"{base}/L999").status_code == 404


def test_list_is_paged_in_id_order(client, library):
    base = f"/api/v1/books/{make_book(library)}/ledger/entries"
    first = client.get(f"{base}?limit=2").json()
    assert [entry["id"] for entry in first["items"]] == ["L001", "L002"]
    rest = client.get(f"{base}?limit=2&cursor={first['next_cursor']}").json()
    assert ([entry["id"] for entry in rest["items"]], rest["next_cursor"]) == (["L003"], None)
    assert rest["counts"]["candidate"] == 2


def test_remaining_candidates_can_be_approved_together(client, library, headers):
    book_id = make_book(library)
    open_book(library.get(book_id).paths.root).ledger.merge(
        "仕上げ", [candidate("API", "API", ["エーピーアイ"])], status="candidate"
    )
    url = f"/api/v1/books/{book_id}/ledger:approve-all"
    assert client.post(url, headers=NO_KEY).status_code == 401

    result = client.post(url, headers=headers).json()
    # 決定と矛盾する候補（tool を「道具」にする）は承認せずに残す
    assert result == {"approved": 2, "held": 1, "revisions_added": 0}
    counts = client.get(f"/api/v1/books/{book_id}/ledger/entries").json()["counts"]
    assert counts == {"decided": 3, "candidate": 1, "rejected": 0}


def test_triage_approves_candidates_that_do_not_clash_with_the_book(client, library, headers):
    book_id = make_book(library)
    # 仕上げの書き方の決まりは、原稿でぶれているものだけが承認される
    write_text(library.get(book_id).paths.draft_path("ch01"), "<p>1 つ目と一つ目。</p>")
    response = client.post(f"/api/v1/books/{book_id}/ledger:triage", headers=headers)
    job = run_job(client, response)  # 振り分けは仕事（202）にする（#269）
    assert (job["kind"], job["result_url"]) == ("ledger_triage", f"/api/v1/books/{book_id}/ledger")
    assert job["summary"].startswith("台帳の候補：自動で承認 1 件")
    counts = client.get(f"/api/v1/books/{book_id}/ledger/entries").json()["counts"]
    assert counts["candidate"] == 0


def test_a_conflicting_candidate_can_replace_the_decision(client, library, headers):
    book_id = make_book(library)
    open_book(library.get(book_id).paths.root).ledger.merge(
        "仕上げ", [candidate("道具の呼び方", "道具", ["ツール"])], status="candidate"
    )
    base = f"/api/v1/books/{book_id}/ledger/entries"
    entry = next(
        entry for entry in client.get(base).json()["items"] if entry["subject"] == "道具の呼び方"
    )
    assert [conflict["id"] for conflict in entry["conflicts"]] == ["L001"]
    url = f"{base}/{entry['id']}:approve"
    assert client.post(url, json={}, headers=with_etag(headers, entry)).status_code == 400
    replaced = client.post(url, json={"replace": True}, headers=with_etag(headers, entry))
    assert replaced.json()["entry"]["status"] == "decided"
    assert client.get(f"{base}/L001").json()["status"] == "rejected"


def test_replace_a_decided_value(client, library, headers):
    """決定の値を差し替えると、決めごとと足した修正項目の数を返す（#58）。"""
    from book_fixtures import write_text, write_two_chapter_book

    book = library.create("台帳の本", simulate=True)
    paths = write_two_chapter_book(book.root)
    write_text(paths.draft_path("ch01"), "<p>外部記憶を使う。</p>")
    open_book(book.root).ledger.save(
        [
            LedgerEntry(
                id="L001",
                kind="用語",
                subject="用語「記憶」",
                value="外部記憶",
                basis="計画",
                decided_in="計画",
            )
        ]
    )
    entry_url = f"/api/v1/books/{book.id}/ledger/entries/L001"
    url = f"{entry_url}:replace-value"
    etag = client.get(entry_url).headers["ETag"]
    assert client.post(url, json={"value": "長期メモリ"}, headers=NO_KEY).status_code == 401
    assert client.post(url, json={"value": " "}, headers=headers).status_code == 422
    response = client.post(url, json={"value": "長期メモリ"}, headers={**headers, "If-Match": etag})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revisions_added"] >= 1
    assert body["entry"]["value"] == "長期メモリ"
    items = client.get(f"/api/v1/books/{book.id}/revisions").json()["items"]
    assert any("外部記憶" in item["problem"] for item in items)
    again = client.post(
        url, json={"value": "長期メモリ"}, headers={**headers, "If-Match": body["entry"]["etag"]}
    )
    assert again.status_code == 400  # 同じ値
