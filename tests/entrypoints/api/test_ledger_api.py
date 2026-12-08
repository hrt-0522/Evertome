"""決めごと台帳の API：候補を読む・承認する・却下する・書き換える。"""

from textbook_creator.domain.ledger import LedgerCandidate, LedgerEntry
from textbook_creator.entrypoints.bootstrap import open_book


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


def test_candidates_are_listed_and_approved_or_rejected_by_a_person(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/ledger"
    state = client.get(base).json()
    # 決定と矛盾する候補（tool を「道具」にする）も候補に入り、矛盾する決定が添えられる
    assert state["counts"] == {"decided": 1, "candidate": 2, "rejected": 0}
    tool = next(entry for entry in state["entries"] if entry["value"] == "道具")
    assert [conflict["id"] for conflict in tool["conflicts"]] == ["L001"]
    assert client.post(f"{base}/{tool['id']}/reject", headers=headers).status_code == 200
    entry_id = next(entry["id"] for entry in state["entries"] if entry["subject"] == "序数")

    # 書き換えと承認は、トークンがなければ断る
    assert client.post(f"{base}/{entry_id}/approve").status_code == 403

    edited = client.put(f"{base}/{entry_id}", json={"avoid": []}, headers=headers)
    assert edited.status_code == 200, edited.text
    approved = client.post(f"{base}/{entry_id}/approve", headers=headers)
    assert approved.status_code == 200, approved.text
    assert approved.json()["counts"] == {"decided": 2, "candidate": 0, "rejected": 1}
    assert [
        entry.value for entry in open_book(library.get(book_id).paths.root).ledger.entries()
    ] == [
        "ツール",
        "1 つ目",
    ]

    # もう候補ではないものは、承認も却下もできない
    assert client.post(f"{base}/{entry_id}/reject", headers=headers).status_code == 400
    assert client.post(f"{base}/L999/approve", headers=headers).status_code == 404


def test_remaining_candidates_can_be_approved_together(client, library, headers):
    book_id = make_book(library)
    open_book(library.get(book_id).paths.root).ledger.merge(
        "仕上げ", [candidate("API", "API", ["エーピーアイ"])], status="candidate"
    )
    base = f"/api/v1/books/{book_id}/ledger"
    assert client.post(f"{base}/approve-all").status_code == 403

    result = client.post(f"{base}/approve-all", headers=headers).json()
    # 決定と矛盾する候補（tool を「道具」にする）は承認せずに残す
    assert (result["approved"], result["held"]) == (2, 1)
    assert result["counts"] == {"decided": 3, "candidate": 1, "rejected": 0}
    assert result["revisions_added"] == 0  # 原稿がないので、直す修正項目はできない


def test_triage_approves_candidates_that_do_not_clash_with_the_book(client, library, headers):
    base = f"/api/v1/books/{make_book(library)}/ledger"
    triaged = client.post(f"{base}/triage", headers=headers).json()
    assert triaged["summary"].startswith("台帳の候補：自動で承認 1 件")
    assert triaged["counts"]["candidate"] == 0


def test_a_conflicting_candidate_can_replace_the_decision(client, library, headers):
    book_id = make_book(library)
    open_book(library.get(book_id).paths.root).ledger.merge(
        "仕上げ", [candidate("道具の呼び方", "道具", ["ツール"])], status="candidate"
    )
    base = f"/api/v1/books/{book_id}/ledger"
    state = client.get(base).json()
    entry = next(entry for entry in state["entries"] if entry["subject"] == "道具の呼び方")
    assert [conflict["id"] for conflict in entry["conflicts"]] == ["L001"]
    assert client.post(f"{base}/{entry['id']}/approve", headers=headers).status_code == 400
    replaced = client.post(f"{base}/{entry['id']}/approve?replace=true", headers=headers).json()
    statuses = {item["id"]: item["status"] for item in replaced["entries"]}
    assert (statuses["L001"], statuses[entry["id"]]) == ("rejected", "decided")


def test_replace_a_decided_value(client, library, headers):
    """決定の値を差し替えると、台帳と足した修正項目の数を返す（#58）。"""
    from book_fixtures import write_text, write_two_chapter_book

    from textbook_creator.domain.ledger import LedgerEntry
    from textbook_creator.entrypoints.bootstrap import open_book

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
    url = f"/api/v1/books/{book.id}/ledger/L001/replace"
    assert client.put(url, json={"value": "長期メモリ"}).status_code == 403
    response = client.put(url, json={"value": "長期メモリ"}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revisions_added"] >= 1
    items = client.get(f"/api/v1/books/{book.id}/revisions").json()["items"]
    assert any("外部記憶" in item["problem"] for item in items)
    assert body["entries"][0]["value"] == "長期メモリ"
    again = client.put(url, json={"value": "長期メモリ"}, headers=headers)
    assert again.status_code == 400  # 同じ値
