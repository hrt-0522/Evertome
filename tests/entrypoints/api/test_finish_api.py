"""仕上げの API：報告を読むだけ。

仕上げは人に返さないので、完成にする・章を戻す操作はない（#41）。
"""

from book_fixtures import write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.progress import ProgressStore
from evertome.generation.domain.book import ChapterProgress, Progress

FINDING = {
    "kind": "表記",
    "pages": ["ch01"],
    "location": "1.1",
    "problem": "全角と半角が混ざる",
    "fix": "半角にそろえる",
    "review": "p1-text",
}
REPORT = {
    "created_at": "2026-12-09T00:00:00+00:00",
    "reviews": [
        {
            "name": "p1-text",
            "title": "第 1 部（一貫性）",
            "summary": "おおむね一貫している",
            "findings": [FINDING],
            "limitations": "",
            "part_summary": ["ch01：用語を定義する"],
            "ledger_candidates": [],
        }
    ],
    "automatic": [{"番号": 0, **FINDING}],
    "finisher": {
        "summary": "直した",
        "batches": [{"summary": "直した", "findings": [0]}],
        "results": [{"finding": 0, "done": True, "note": "半角にした"}],
    },
    "human": [],
    "human_items": [],
    "check_items": [],
    "ledger_candidates": 0,
    "ledger": {"candidates": 0, "conflicts": 0},
    "checks": {"summary": "1 ファイル", "problems": []},
    "diff": "finish/changes.diff",
    "needs_human_chapters": [],
    "assumptions": ["読者は Python を書ける"],
    "ledger_conflicts": "",
    "limitations": [],
}


def make_book(library) -> str:
    book = library.create("仕上げの本")
    write_two_chapter_book(book.root)
    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id=chapter_id, title="", part_id="p1", plan_digest="", status="passed"
                )
                for chapter_id in ("ch01", "ch02")
            ],
        )
    )
    return book.id


def test_finish_shows_the_report_after_the_finish_run(client, library):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/finish"
    assert client.get(base).json()["report"] is None

    paths = library.get(book_id).paths
    write_json_atomic(paths.finish_report_path, REPORT)
    write_json_atomic(paths.finish_state_path, {"status": "completed"})
    shown = client.get(base).json()
    assert shown["state"]["status"] == "completed"
    assert shown["report"]["automatic"][0]["number"] == 0  # 記録の「番号」は number で返す
    assert shown["report"]["finisher"]["results"][0]["done"] is True
    assert shown["diff"] == ""
    assert client.get(f"/api/v1/books/{book_id}").json()["status"]["next_graph"] == "revise"


def test_the_last_report_stays_readable_while_the_finish_waits_to_run_again(client, library):
    # 仕上げのあとに計画をやり直すと、状態だけが「もう一度仕上げる」に戻り、前の報告は残る
    book_id = make_book(library)
    paths = library.get(book_id).paths
    write_json_atomic(paths.finish_report_path, REPORT)
    write_json_atomic(paths.finish_state_path, {"status": "completed"})
    open_book(paths.root).finish.require_recheck()

    shown = client.get(f"/api/v1/books/{book_id}/finish")
    assert shown.status_code == 200
    assert shown.json()["state"]["status"] == "pending" and shown.json()["report"]
    overview = client.get(f"/api/v1/books/{book_id}")
    assert overview.status_code == 200 and overview.json()["finish"]["status"] == "pending"


def test_complete_and_reopen_are_gone(client, library, headers):
    book_id = make_book(library)
    base = f"/api/v1/books/{book_id}/finish"
    assert client.post(f"{base}/complete", json={"note": ""}, headers=headers).status_code in (
        404,
        405,
    )
    gone = client.post(
        f"{base}/reopen", json={"chapters": ["ch02"], "reason": "x"}, headers=headers
    )
    assert gone.status_code in (404, 405)
    assert ProgressStore(library.get(book_id).paths).progress().find("ch02").status == "passed"
