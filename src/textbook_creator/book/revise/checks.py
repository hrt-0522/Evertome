"""機械の検査の誤りを、修正項目の候補にする（決まった手順なので、プログラムで行う）。

- 章ごとに、原稿と参考文献だけで確かめられる検査（manuscript_problems）を動かす。
  ページ・CSS・図は書き出さない（速く、成果物を変えない）
- 出典のキーの食い違い（同じキーが別の URL を指す）は、章ごとに出すと 1 件が何章にも重なるので、
  キーごとに 1 件にまとめ、関わる章をすべて直すページにする
- 台帳に反する言い方も、章ごとに出すと同じ決めごとが何章にも重なるので、
  決めごとと部ごとに 1 件にまとめる（直す役が 1 回に直す量を、部の大きさに抑える）
- 機械で確かめられる誤りなので、はじめから採用にして直すループに直させる（2026-11-11 本人の決定）
- 前に同じ項目を作っていれば（見送りにしたものも）作り直さない
"""

from collections import defaultdict
from typing import Any

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.revise.items import RevisionItem, RevisionStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.check import manuscript_problems, visible_text
from textbook_creator.book.write.ledger import Ledger, avoid_hits
from textbook_creator.book.write.site import read_references

KEY_CONFLICT_PREFIX = "出典のキー "
LEDGER_PREFIX = "本文に台帳で使わない言い方"
LEDGER_REQUEST = (
    "台帳の決めごとに合わせて言い換える。引用や製品の画面の文言など、"
    "言い換えると意味が変わる箇所は直さず、理由を報告する"
)
KEY_CONFLICT_REQUEST = (
    "同じ資料なら、どの章でも同じ URL にそろえる。別の資料なら、どれかのキーを変える"
)


def chapter_ids(design: dict[str, Any]) -> list[str]:
    return [
        chapter["id"]
        for part in design["outline"].get("parts", [])
        for chapter in part.get("chapters", [])
    ]


def citation_key_conflicts(paths: BookPaths) -> dict[str, list[str]]:
    """キー → そのキーを使っているページ（URL が 1 つにそろっていないキーだけ）。"""
    urls_by_key: dict[str, dict[str, frozenset[str]]] = defaultdict(dict)
    for references_path in sorted(paths.manuscript_dir.glob("*/references.tsv")):
        references, _ = read_references(references_path.read_text(encoding="utf-8"))
        for reference in references:
            urls_by_key[reference.key][references_path.parent.name] = frozenset(reference.urls)
    return {
        key: sorted(pages) for key, pages in urls_by_key.items() if len(set(pages.values())) > 1
    }


def check_candidates(paths: BookPaths) -> list[tuple[list[str], str, str]]:
    """（直すページ、問題、頼み方）の並び。"""
    design = PlanStore(paths).latest_design()
    if design is None:
        return []
    entries = Ledger(paths).entries()
    candidates: list[tuple[list[str], str, str]] = []
    for chapter_id in chapter_ids(design):
        for problem in manuscript_problems(paths, chapter_id, entries):
            if problem.startswith((KEY_CONFLICT_PREFIX, LEDGER_PREFIX)):
                continue  # キーごと・決めごとと部ごとにまとめて下で足す
            candidates.append(([chapter_id], problem, ""))
    candidates += ledger_candidates(paths, design, entries)
    for key, pages in sorted(citation_key_conflicts(paths).items()):
        problem = f"出典のキー {key} が、ページによって別の URL を指している（{'、'.join(pages)}）"
        candidates.append((pages, problem, KEY_CONFLICT_REQUEST))
    return candidates


def import_check_candidates(paths: BookPaths) -> list[RevisionItem]:
    """機械の検査の誤りを修正項目として足す（はじめから採用）。足した項目を返す。

    もう出てこない誤りの項目（まだ直していないもの）は見送りにする（直ったか、決めごとが変わった）。
    """
    store = RevisionStore(paths)
    found = check_candidates(paths)
    store.decline_stale_checks({(tuple(pages), problem) for pages, problem, _ in found})
    known = {(tuple(item.pages), item.problem) for item in store.items() if item.source == "check"}
    added = []
    for pages, problem, request in found:
        if (tuple(pages), problem) in known:
            continue
        added.append(store.add("check", pages, problem, request=request))
        known.add((tuple(pages), problem))
    return added


def ledger_candidates(
    paths: BookPaths, design: dict[str, Any], entries: list
) -> list[tuple[list[str], str, str]]:
    """台帳に反する言い方を、決めごとと部ごとに 1 件にまとめる。"""
    found: dict[tuple[str, str], tuple[str, set[str], list[str]]] = {}
    subject_by_value = {entry.value: entry.subject for entry in entries}
    for part in design["outline"].get("parts", []):
        for chapter in part.get("chapters", []):
            draft = paths.draft_path(chapter["id"])
            if not draft.exists():
                continue
            text = visible_text(draft.read_text(encoding="utf-8"))
            for phrase, entry in avoid_hits(text, entries):
                # 同じ正しい値の決めごとが重なっていても、直すのは 1 回で済むようにまとめる
                key = (entry.value, part["id"])
                title, phrases, pages = found.setdefault(key, (part.get("title", ""), set(), []))
                phrases.add(phrase)
                if chapter["id"] not in pages:
                    pages.append(chapter["id"])
    candidates = []
    for (value, _), (title, phrases, pages) in sorted(found.items()):
        problem = (
            f"{LEDGER_PREFIX}「{'」「'.join(sorted(phrases))}」がある"
            f"（{subject_by_value[value]}は「{value}」と書く。{title}）"
        )
        candidates.append((pages, problem, LEDGER_REQUEST))
    return candidates
