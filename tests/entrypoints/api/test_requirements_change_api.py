"""要件書を変えたら、影響を見積もってから人が選ぶ（#62、#47 の D1）。"""

import json
import time

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from textbook_creator.entrypoints.bootstrap import open_book

from .conftest import NO_KEY


def wait_until(predicate, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError("時間内に終わりませんでした")


def draft_etag(client, base):
    return client.get(f"{base}/intake").headers["ETag"]


def test_commit_assesses_then_replans_only_when_chosen(client, library, headers):
    book = library.create("変える本", simulate=True)
    write_two_chapter_book(book.root)
    open_book(book.root).intake.commit(REQUIREMENTS)  # 設計書はバージョン 1 で作った
    base = f"/api/v1/books/{book.id}"

    draft = {**REQUIREMENTS, "in_scope": ["ループ", "道具", "評価", "MCP"]}
    edited = client.put(
        f"{base}/intake/draft",
        json=draft,
        headers={**headers, "If-Match": draft_etag(client, base)},
    )
    assert edited.status_code == 200, edited.text
    assert edited.headers["ETag"] == edited.json()["draft_etag"]
    committed = client.post(
        f"{base}/intake:commit", headers={**headers, "If-Match": edited.json()["draft_etag"]}
    )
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

    decide = f"{base}/intake/change:decide"
    assert client.post(decide, json={"decision": "whole"}, headers=NO_KEY).status_code == 401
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
    base = f"/api/v1/books/{book.id}"
    again = client.post(f"{base}/intake/change:assess", headers=headers)
    assert again.status_code == 202, again.text
    assert again.json()["kind"] == "requirements_assessment"
    assert again.headers["Location"] == f"/api/v1/jobs/{again.json()['id']}"
    wait_until(
        lambda: (
            (client.get(f"{base}/intake").json().get("change") or {}).get("status") == "assessed"
        )
    )


def test_partial_update_skips_the_plan_and_writes_only_the_new_chapter(client, library, headers):
    """一部を直すを選ぶと、裏で設計書を直し、計画を通らずに実行（足した章だけ）が始まる（#64）。"""
    from textbook_creator.application import requirements_change
    from textbook_creator.common.files import write_json_atomic

    book = library.create("一部を直す本", simulate=True)
    paths = write_two_chapter_book(book.root)
    design = json.loads((paths.design_dir / "v001.json").read_text(encoding="utf-8"))
    design["parts"] = [
        {
            "part_id": "p1",
            "chapters": [
                {
                    "chapter_id": chapter_id,
                    "sections": [{"id": f"{number}.1", "title": "節", "points": ["a"]}],
                    "acceptance": ["読める"],
                }
                for number, chapter_id in ((1, "ch01"), (2, "ch02"))
            ],
        }
    ]
    write_json_atomic(paths.design_dir / "v001.json", design)
    services = open_book(book.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "in_scope": ["ループ", "MCP"]})
    write_json_atomic(
        requirements_change.record_path(services, 2),
        {
            "version": 2,
            "previous": 1,
            "status": "assessed",
            "decision": "",
            "scope": "partial",
            "reason": "MCP が増えた",
            "rewrite": [],
            "new_chapters": [
                {"title": "MCP", "part_id": "p1", "after": "ch01", "scope": "", "reason": "増えた"}
            ],
            "other": [],
        },
    )
    base = f"/api/v1/books/{book.id}"
    chosen = client.post(
        f"{base}/intake/change:decide", json={"decision": "partial"}, headers=headers
    )
    assert chosen.status_code == 200, chosen.text
    wait_until(lambda: not client.get(f"{base}/intake").json()["busy"])
    record = (book.root / "requirements" / "changes" / "v002.json").read_text(encoding="utf-8")
    assert '"applied"' in record, record
    status = wait_until(lambda: (s := client.get(base).json()["status"]) and s["alive"] and s)
    assert status["graph"] == "write"
    design = open_book(book.root).plan.latest_design()
    assert design["version"] == 2 and [
        c["id"] for c in design["outline"]["parts"][0]["chapters"]
    ] == [
        "ch01",
        "ch03",
        "ch02",
    ]
