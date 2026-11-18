"""要件書を変えたら、影響を見積もってから人が選ぶ（#62、#47 の D1）。"""

import time

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from textbook_creator.entrypoints.bootstrap import open_book


def wait_until(predicate, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError("時間内に終わりませんでした")


def test_commit_assesses_then_replans_only_when_chosen(client, library, headers):
    book = library.create("変える本", simulate=True)
    write_two_chapter_book(book.root)
    open_book(book.root).intake.commit(REQUIREMENTS)  # 設計書は版 1 で作った
    base = f"/api/books/{book.id}"

    draft = {**REQUIREMENTS, "in_scope": ["ループ", "道具", "評価", "MCP"]}
    assert client.put(f"{base}/intake/draft", json=draft, headers=headers).status_code == 200
    committed = client.post(f"{base}/intake/commit", headers=headers)
    assert committed.status_code == 200, committed.text
    assert committed.json()["version"]["number"] == 2
    assert committed.json()["status"]["graph"] != "plan"  # すぐ計画に戻らない

    state = wait_until(
        lambda: (
            (s := client.get(f"{base}/intake").json())
            and (s.get("change") or {}).get("status") == "assessed"
            and s
        )
    )
    change = state["change"]
    assert change["version"] == 2 and change["rewrite"][0]["chapter_id"] == "ch01"
    assert client.get(base).json()["status"]["next_graph"] != "plan"

    decide = f"{base}/intake/change/decide"
    assert client.post(decide, json={"decision": "whole"}).status_code == 403
    partial = client.post(decide, json={"decision": "partial"}, headers=headers)
    assert partial.status_code == 400  # D2 で作る
    chosen = client.post(decide, json={"decision": "whole"}, headers=headers)
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()["status"]["graph"] == "plan"
    assert chosen.json()["change"]["decision"] == "whole"


def test_assess_again_after_a_failure(client, library, headers):
    book = library.create("見積もり直す本", simulate=True)
    paths = write_two_chapter_book(book.root)
    services = open_book(book.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "volume": "5 部 15 章"})
    (paths.requirements_dir / "changes").mkdir(parents=True)
    (paths.requirements_dir / "changes" / "v002.json").write_text(
        '{"version": 2, "previous": 1, "status": "failed", "error": "利用枠", "decision": ""}',
        encoding="utf-8",
    )
    base = f"/api/books/{book.id}"
    again = client.post(f"{base}/intake/change/assess", headers=headers)
    assert again.status_code == 200, again.text
    wait_until(
        lambda: (
            (client.get(f"{base}/intake").json().get("change") or {}).get("status") == "assessed"
        )
    )
