"""画面のために application に置いた手順と、画面に返す形（PR 4b で server から移したもの）。

HTTP を通した確かめは tests/entrypoints/api にある。ここは HTTP なしで、手順そのものを確かめる。
"""

import pytest
from book_fixtures import write_two_chapter_book

from evertome.common.files import write_json_atomic
from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application import books, ledger, revisions
from evertome.generation.application.etags import StaleItemError, item_etag
from evertome.generation.domain.book import Book, ChapterProgress, Progress
from evertome.generation.domain.ledger import LedgerCandidate, LedgerEntry
from evertome.generation.domain.revisions import RevisionError
from evertome.generation.domain.triage import TriageReport


@pytest.fixture
def services(tmp_path):
    write_two_chapter_book(tmp_path)
    write_json_atomic(tmp_path / "book.json", {"name": "本", "simulate": True})
    return open_book(tmp_path)


# ---- 本のまとめ・進み具合・仕上げ ----


def test_book_summary_lists_every_part_of_the_book(services):
    book = Book(id="本", name="本", root=services.paths.root, simulate=True, created_at="")
    summary = books.book_summary(services, book)
    assert list(summary) == [
        "book",
        "intake",
        "writing",
        "assets",
        "revisions",
        "finish",
        "settings",
        "etag",
    ]
    assert summary["book"] == book.to_json()
    assert summary["writing"] is None  # 実行がまだない
    assert summary["revisions"] is None and summary["finish"] is None
    # コードの検証は既定で切（#68）。取りに行ってよいデータの置き場も空（#91）
    # 修正項目は既定で自動で直す。公開用の名前は空。印は book.json の中身から作る（#144）
    assert summary["settings"] == {
        "verify_code": False,
        "sources": None,
        "verify_domains": [],
        "auto_revise": True,
        "publish_slug": "",
        "etag": summary["etag"],
    }


def test_progress_summary_reports_chapters_and_published_pages(services):
    services.progress.save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id="ch01", title="一", part_id="p1", plan_digest="", status="passed"
                ),
                ChapterProgress(
                    id="ch02", title="二", part_id="p1", plan_digest="", waiting_for=["icon"]
                ),
            ],
        )
    )
    page = services.paths.published_page_path("ch01")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text("<html></html>", encoding="utf-8")

    summary = books.progress_summary(services)
    assert summary is not None
    assert summary["design_version"] == "v001"
    assert summary["waiting"] == 1
    assert [(chapter["id"], chapter["page"]) for chapter in summary["chapters"]] == [
        ("ch01", True),
        ("ch02", False),
    ]
    assert summary["chapters"][1]["status_label"] == "素材待ち"
    assert (summary["site"], summary["conflicts"]) == (False, False)


def test_finish_view_without_finishing_has_an_empty_state_and_no_diff(services):
    assert books.finish_view(services) == {"state": {}, "report": None, "diff": ""}


def test_finish_view_adds_the_diff_of_the_finishing_agent(services):
    write_json_atomic(services.paths.finish_state_path, {"status": "awaiting_human"})
    diff_path = services.paths.finish_dir / "changes.diff"
    diff_path.write_text("--- a\n+++ b\n", encoding="utf-8")
    view = books.finish_view(services)
    assert view["state"] == {"status": "awaiting_human"}
    assert view["diff"] == "--- a\n+++ b\n"


# ---- 修正項目 ----


def test_add_human_revision_refuses_unknown_pages(services):
    with pytest.raises(RevisionError, match="知らないページ：ch09、x"):
        revisions.add_human_revision(services, ["ch01", "ch09", "x"], "問題", "", "")
    assert services.revisions.items() == []


def test_add_human_revision_adds_an_accepted_item(services):
    item = revisions.add_human_revision(services, ["ch01", "appA"], "問題", "頼み", "1.1")
    assert (item.source, item.status, item.pages) == ("human", "accepted", ["ch01", "appA"])
    assert (item.request, item.location) == ("頼み", "1.1")


def test_update_revision_checks_pages_before_looking_for_the_item(services):
    with pytest.raises(RevisionError, match="知らないページがあります"):
        revisions.update_revision(services, "r9999", '"x"', pages=["ch09"])
    with pytest.raises(KeyError):
        revisions.update_revision(services, "r9999", '"x"', pages=["ch01"])


def test_update_revision_keeps_what_is_not_given(services):
    item = revisions.add_human_revision(services, ["ch01"], "問題", "頼み", "1.1")
    edited = revisions.update_revision(services, item.id, item_etag(item), request="新しい頼み")
    assert (edited.pages, edited.location, edited.request) == (["ch01"], "1.1", "新しい頼み")


def test_update_revision_refuses_a_stale_etag_and_changes_nothing(services):
    item = revisions.add_human_revision(services, ["ch01"], "問題", "頼み", "1.1")
    stale = item_etag(item)
    revisions.update_revision(services, item.id, stale, request="先に直した")
    with pytest.raises(StaleItemError):
        revisions.update_revision(services, item.id, stale, status="declined")
    assert services.revisions.find(item.id).status == "accepted"


def test_update_revision_edits_then_moves_the_status_or_nothing(services):
    item = revisions.add_human_revision(services, ["ch01"], "問題", "頼み", "1.1")
    moved = revisions.update_revision(
        services, item.id, item_etag(item), request="直し方", status="declined", note="不要"
    )
    assert (moved.request, moved.status) == ("直し方", "declined")
    assert [entry.event for entry in moved.history][-2:] == ["書き直し", "見送り"]
    # 移れない状態なら、中身も書き直さない
    with pytest.raises(RevisionError):
        revisions.update_revision(
            services, item.id, item_etag(moved), request="別の直し方", status="accepted"
        )
    assert services.revisions.find(item.id).request == "直し方"


def test_revisions_view_lists_items_counts_and_pages(services):
    revisions.add_human_revision(services, ["ch01"], "問題", "頼み", "1.1")
    view = revisions.revisions_view(services)
    assert [page["id"] for page in view["pages"]] == ["index", "ch01", "ch02", "appA"]
    assert view["counts"]["accepted"] == 1
    assert view["items"][0]["etag"] == item_etag(services.revisions.find("r0001"))


# ---- 決めごと台帳 ----


def candidate(subject: str, value: str, avoid: list[str]) -> LedgerCandidate:
    return LedgerCandidate(kind="用語", subject=subject, value=value, avoid=avoid, basis="")


def ledger_with_a_conflict(services) -> None:
    services.ledger.save(
        [
            LedgerEntry(
                kind="用語", subject="tool", value="ツール", avoid=[], basis="", decided_in="計画"
            )
        ]
    )
    services.ledger.merge(
        "仕上げ",
        [candidate("序数", "1 つ目", ["一つ目"]), candidate("tool", "道具", [])],
        status="candidate",
    )


def test_ledger_view_adds_conflicting_decisions_only_to_candidates(services):
    ledger_with_a_conflict(services)
    view = ledger.ledger_view(services)
    by_value = {entry["value"]: entry for entry in view["entries"]}
    assert by_value["ツール"]["conflicts"] == []
    assert by_value["1 つ目"]["conflicts"] == []
    assert [conflict["id"] for conflict in by_value["道具"]["conflicts"]] == ["L001"]
    assert view["counts"] == {"decided": 1, "candidate": 2, "rejected": 0}


def test_approve_all_holds_conflicting_candidates_with_a_note(services, monkeypatch):
    ledger_with_a_conflict(services)
    imported = []
    monkeypatch.setattr(
        ledger, "import_check_candidates", lambda given: imported.append(given) or ["r1", "r2"]
    )
    assert ledger.approve_all_candidates(services) == (1, 1, 2)
    assert imported == [services]
    held = next(entry for entry in services.ledger.all_entries() if entry.value == "道具")
    assert held.status == "candidate" and held.note  # 理由をメモして残す


def test_approve_and_import_imports_the_checks_after_approving(services, monkeypatch):
    ledger_with_a_conflict(services)
    statuses = []

    def record(given):
        statuses.append({entry.value: entry.status for entry in given.ledger.all_entries()})
        return []

    monkeypatch.setattr(ledger, "import_check_candidates", record)
    entry_id = next(entry.id for entry in services.ledger.candidates() if entry.value == "道具")
    entry, added = ledger.approve_and_import(services, entry_id, replace=True)
    assert (entry.status, added) == ("decided", 0)
    # 取り込むのは承認したあと（矛盾する決定は取り消されている）
    assert statuses == [{"ツール": "rejected", "1 つ目": "candidate", "道具": "decided"}]


def test_unchanged_entry_refuses_a_stale_etag(services):
    ledger_with_a_conflict(services)
    entry = next(entry for entry in services.ledger.candidates() if entry.value == "1 つ目")
    with ledger.unchanged_entry(services, entry.id, item_etag(entry)):
        services.ledger.edit(entry.id, avoid=["一つめ"])
    stale = item_etag(entry)
    with pytest.raises(StaleItemError), ledger.unchanged_entry(services, entry.id, stale):
        pytest.fail("古い印では中を動かさない")
    with pytest.raises(KeyError), ledger.unchanged_entry(services, "L999", item_etag(entry)):
        pytest.fail("ない項目では中を動かさない")


def test_triage_and_import_returns_the_report_and_the_number_added(services, monkeypatch):
    report = TriageReport()
    monkeypatch.setattr(ledger, "triage_candidates", lambda given: report)
    monkeypatch.setattr(ledger, "import_check_candidates", lambda given: ["r1"])
    assert ledger.triage_and_import(services) == (report, 1)
