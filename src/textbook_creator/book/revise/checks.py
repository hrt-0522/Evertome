"""機械の検査の誤りを、修正項目の候補にする（決まった手順なので、プログラムで行う）。

- 章ごとに、原稿と参考文献だけで確かめられる検査（manuscript_problems）を動かす。
  ページ・CSS・図は書き出さない（速く、成果物を変えない）
- 出典のキーの食い違い（同じキーが別の URL を指す）は、章ごとに出すと 1 件が何章にも重なるので、
  キーごとに 1 件にまとめ、関わる章をすべて直すページにする
- 前に同じ候補を作っていれば（見送りにしたものも）作り直さない
"""

from collections import defaultdict
from typing import Any

from textbook_creator.book.plan.store import PlanStore
from textbook_creator.book.revise.items import RevisionItem, RevisionStore
from textbook_creator.book.workspace import BookPaths
from textbook_creator.book.write.check import manuscript_problems
from textbook_creator.book.write.ledger import Ledger
from textbook_creator.book.write.site import read_references

KEY_CONFLICT_PREFIX = "出典のキー "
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
            if problem.startswith(KEY_CONFLICT_PREFIX):
                continue  # キーごとにまとめて下で足す
            candidates.append(([chapter_id], problem, ""))
    for key, pages in sorted(citation_key_conflicts(paths).items()):
        problem = f"出典のキー {key} が、ページによって別の URL を指している（{'、'.join(pages)}）"
        candidates.append((pages, problem, KEY_CONFLICT_REQUEST))
    return candidates


def import_check_candidates(paths: BookPaths) -> list[RevisionItem]:
    """機械の検査の誤りを候補として足す。足した項目を返す。"""
    store = RevisionStore(paths)
    known = {(tuple(item.pages), item.problem) for item in store.items() if item.source == "check"}
    added = []
    for pages, problem, request in check_candidates(paths):
        if (tuple(pages), problem) in known:
            continue
        added.append(store.add("check", pages, problem, request=request))
        known.add((tuple(pages), problem))
    return added
