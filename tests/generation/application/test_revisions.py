"""修正フェーズ：修正項目の置き場と、機械の検査から候補を作る取り込み。"""

import pytest
from book_fixtures import write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.plan import PlanStore
from evertome.generation.application.revisions import (
    citation_key_conflicts,
    import_check_candidates,
    revision_summary,
)
from evertome.generation.domain.revisions import RevisionError


def test_items_start_as_candidate_or_accepted_by_source(tmp_path):
    services = open_book(tmp_path)
    store = services.revisions
    assert revision_summary(services) is None
    mine = store.add("human", ["ch05"], "5.4 が分かりにくい", request="例を足す")
    reader = store.add("feedback", ["ch05"], "ここ違うと思う", quoted=True)
    assert (mine.id, mine.status) == ("r0001", "accepted")
    assert (reader.id, reader.status, reader.quoted) == ("r0002", "candidate", True)
    assert revision_summary(services)["counts"]["candidate"] == 1


def test_human_transitions_are_limited(tmp_path):
    store = open_book(tmp_path).revisions
    item = store.add("feedback", ["ch01"], "誤り", quoted=True)
    assert item.status == "candidate"
    assert store.set_status(item.id, "accepted").status == "accepted"
    assert store.set_status(item.id, "declined").status == "declined"
    assert store.set_status(item.id, "candidate").status == "candidate"
    with pytest.raises(RevisionError):
        store.set_status(item.id, "fixed")  # 直したは直すループだけが付ける
    events = [entry.event for entry in store.find(item.id).history]
    assert events[1:] == ["採用", "見送り", "候補"]
    # 機械の検査で見つかったもの（台帳の決めごとからのずれなど）は、はじめから採用になる
    assert store.add("check", ["ch01"], "台帳からのずれ").status == "accepted"


def test_edit_keeps_the_reported_problem(tmp_path):
    store = open_book(tmp_path).revisions
    item = store.add("feedback", ["ch01"], "読者の文", quoted=True)
    edited = store.edit(item.id, pages=["ch01", "ch02"], request="二つの章でそろえる")
    assert edited.problem == "読者の文" and edited.pages == ["ch01", "ch02"]
    with pytest.raises(RevisionError):
        store.edit(item.id, pages=[" "])
    with pytest.raises(RevisionError):
        store.add("human", [], "ページがない")


def test_check_candidates_group_key_conflicts_and_are_not_repeated(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    assert PlanStore(paths).latest_design() is not None
    assert citation_key_conflicts(paths) == {"DOC": ["ch01", "ch02"]}

    added = import_check_candidates(open_book(paths.root))
    problems = {item.problem: item for item in added}
    conflict = next(item for item in added if "DOC" in item.problem)
    assert conflict.pages == ["ch01", "ch02"] and conflict.status == "accepted"
    assert sum("DOC" in problem for problem in problems) == 1  # 章ごとに重ならない
    assert any(
        "番号がない" in problem and item.pages == ["ch02"] for problem, item in problems.items()
    )

    open_book(paths.root).revisions.set_status(conflict.id, "declined")
    assert import_check_candidates(open_book(paths.root)) == []  # 見送りにしたものも作り直さない


def test_check_items_that_no_longer_appear_are_declined(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    store = open_book(paths.root).revisions
    stale = store.add("check", ["ch01"], "もう出てこない誤り")
    fixing = store.add("check", ["ch01"], "直している最中の誤り")
    store.start_fixing(fixing.id)

    import_check_candidates(open_book(paths.root))
    assert store.find(stale.id).status == "declined"
    assert "もう出てこない" in store.find(stale.id).history[-1].note
    assert store.find(fixing.id).status == "fixing"  # 直すループが持っているものは触らない


def test_judgments_accept_or_decline_and_never_leave_a_question(tmp_path):
    store = open_book(tmp_path).revisions
    fix = store.add("finish", ["ch01"], "表と本文の数字が違う", request="人が判断する")
    duplicate = store.add("finish", ["ch01"], "同じ食い違い")
    unclear = store.add("finish", ["ch02"], "どちらでもよい言い回し")
    human = store.add("human", ["ch01"], "あなたが足した")
    store.set_status(human.id, "candidate")
    assert [item.id for item in store.unjudged()] == [fix.id, duplicate.id, unclear.id]

    store.apply_judgment(fix.id, "fix", "表 1-1 を本文の 20 回に合わせる", "本文が正しい")
    store.apply_judgment(duplicate.id, "duplicate", "", f"{fix.id} と同じ問題")
    store.apply_judgment(unclear.id, "not_a_problem", "", "本のほうが正しい")
    assert store.find(fix.id).status == "accepted"
    assert store.find(fix.id).request == "表 1-1 を本文の 20 回に合わせる"
    assert store.find(duplicate.id).status == "declined"
    assert store.find(unclear.id).status == "declined"
    with pytest.raises(RevisionError):
        store.apply_judgment(human.id, "ask", "", "人に聞く判断はもうない")
    assert store.unjudged() == []

    summary = revision_summary(open_book(tmp_path))
    assert (summary["yours"], summary["unjudged"]) == (1, 0)  # 人が戻した候補だけ


def test_candidates_left_with_a_question_before_are_judged_again(tmp_path):
    """2026-11-18 より前に「著者に聞く」で残った候補は、新しい決まりで決め直す（#52）。"""
    store = open_book(tmp_path).revisions
    legacy = store.add("finish", ["ch02"], "用語の定義が章で違う")
    items = store.items()
    items[0].judged, items[0].ask = True, "どちらの定義にしますか。案 A…"
    store.save(items)
    assert [item.id for item in store.unjudged()] == [legacy.id]

    store.apply_judgment(legacy.id, "fix", "ch01 の定義にそろえる", "先に出る章が正")
    decided = store.find(legacy.id)
    assert (decided.status, decided.ask) == ("accepted", "")
    assert store.unjudged() == []


# ---- 章を書き直す項目（#41 の ②） ------------------------------------------------


def test_rewrite_items_name_exactly_one_chapter(tmp_path):
    store = open_book(tmp_path).revisions
    item = store.add("human", ["ch18"], "取り決め違反で検査していない", kind="rewrite")
    assert (item.kind, item.status, item.pages) == ("rewrite", "accepted", ["ch18"])
    assert store.add("human", ["ch01"], "1.1 が短い").kind == "fix"  # ふだんは直す項目
    with pytest.raises(RevisionError, match="章を 1 つだけ"):
        store.add("human", ["ch01", "ch02"], "2 章ぶん", kind="rewrite")
    with pytest.raises(RevisionError, match="章を 1 つだけ"):
        store.edit(item.id, pages=["ch18", "ch19"])
    with pytest.raises(RevisionError, match="章を 1 つだけ"):
        store.add("human", ["appA"], "付録を書き直す", kind="rewrite")


def test_rewrite_items_from_the_screen_must_name_a_chapter_of_the_design(tmp_path):
    from evertome.generation.application.revisions import add_human_revision

    write_two_chapter_book(tmp_path)
    services = open_book(tmp_path)
    item = add_human_revision(services, ["ch02"], "書き直したい", "", "", kind="rewrite")
    assert item.kind == "rewrite"
    # 表紙の本文も、執筆役が書き直せる（#80）。付録は書き直せない
    cover = add_human_revision(services, ["index"], "表紙を書く", "", "", kind="rewrite")
    assert (cover.kind, cover.pages) == ("rewrite", ["index"])
    with pytest.raises(RevisionError, match="章を 1 つだけ"):
        add_human_revision(services, ["ch01", "index"], "2 ページ", "", "", kind="rewrite")


def test_placeholders_become_rewrites_only_when_the_code_is_verified(tmp_path):
    """伏せ字は直す役では埋められない。検証が入っている本だけ、章を書き直す項目にする（#91）。"""
    from evertome.common.files import read_json, write_json_atomic

    paths = write_two_chapter_book(tmp_path)
    draft = paths.draft_path("ch01")
    draft.write_text(
        draft.read_text(encoding="utf-8") + "<pre><code>step 0 loss x.xxx</code></pre>\n",
        encoding="utf-8",
    )
    added = import_check_candidates(open_book(paths.root))
    assert not any("値の伏せ字" in item.problem for item in added)  # 切：直す役に消させない

    meta = read_json(paths.meta_path) or {}
    write_json_atomic(paths.meta_path, {**meta, "verify_code": True})
    added = import_check_candidates(open_book(paths.root))
    placeholder = next(item for item in added if "値の伏せ字" in item.problem)
    assert placeholder.kind == "rewrite" and placeholder.pages == ["ch01"]
    assert placeholder.status == "accepted" and "verify/" in placeholder.request


def test_chapters_set_aside_become_rewrite_items_once(tmp_path):
    """要確認で止まった章は、残った指摘を添えて「章を書き直す」項目にする（#127）。"""
    from evertome.generation.adapters.storage.progress import ChapterRounds, ProgressStore
    from evertome.generation.domain.book import ChapterProgress, Progress

    paths = write_two_chapter_book(tmp_path)
    ProgressStore(paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id="ch01",
                    title="一",
                    part_id="p1",
                    plan_digest="x",
                    status="needs_human",
                    attempts=2,
                    note="内容の検査が合格にしていない（誤り 1 件）",
                ),
                ChapterProgress(id="ch02", title="二", part_id="p1", plan_digest="x"),
            ],
        )
    )
    ChapterRounds(paths).save_round_file(
        "ch01",
        2,
        2,
        "content",
        {
            "passed": False,
            "errors": [
                {
                    "location": "1.2 節",
                    "problem": "第6章への参照がリンクになっていない",
                    "fix": "リンクにする",
                }
            ],
        },
    )

    added = import_check_candidates(open_book(paths.root))
    rewrite = next(item for item in added if item.kind == "rewrite")
    assert rewrite.pages == ["ch01"] and rewrite.status == "accepted"
    assert "内容の検査が合格にしていない" in rewrite.request
    assert "第6章への参照がリンクになっていない" in rewrite.request
    assert not any(item.kind == "rewrite" and item.pages == ["ch02"] for item in added)

    # 書き直しても要確認のまま・人が見送った、どちらでも同じ章に項目を作り直さない
    open_book(paths.root).revisions.set_status(rewrite.id, "declined")
    assert not any(
        item.kind == "rewrite" for item in import_check_candidates(open_book(paths.root))
    )
