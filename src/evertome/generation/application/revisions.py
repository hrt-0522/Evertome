"""機械の検査の誤りを、修正項目の候補にする（決まった手順なので、プログラムで行う）。

- 章ごとに、原稿と参考文献だけで確かめられる検査（manuscript_problems）を動かす。
  ページ・CSS・図は書き出さない（速く、成果物を変えない）
- 出典のキーの食い違い（同じキーが別の URL を指す）は、章ごとに出すと 1 件が何章にも重なるので、
  キーごとに 1 件にまとめ、関わる章をすべて直すページにする
- 台帳に反する言い方も、章ごとに出すと同じ決めごとが何章にも重なるので、
  決めごとと部ごとに 1 件にまとめる（直す役が 1 回に直す量を、部の大きさに抑える）
- 機械で確かめられる誤りなので、はじめから採用にして直すループに直させる（2026-11-11 本人の決定）
- 前に同じ項目を作っていれば（見送りにしたものも）作り直さない
- 値の伏せ字は、コードを動かさないと直せない。コードの検証が入っている本では「章を書き直す」
  項目にして、検証役つきの章の試行で埋める。入っていない本では項目にしない（直す役は値を
  持たないので、出力例や表を消して片づけてしまう。#91）
- 要確認で止まった章（試行の上限まで合格しなかった章）は「章を書き直す」項目にして、最後の周の
  検査の指摘を添えて直すループに直させる（#127。人が項目を足さなくても合格まで進める）。
  1 つの章に 1 回だけ作る。書き直しても要確認になった・人が見送ったら、作り直さない

画面とチャット欄が使う、修正項目のまとめ（revision_summary）と直せるページの一覧（revision_pages）、
画面の修正項目の手順（人が足す・直す）もここに置く。
"""

from collections import defaultdict
from typing import Any

from evertome.common.files import now_iso
from evertome.generation.application import review_returns
from evertome.generation.application.checks import (
    PLACEHOLDER_PROBLEM,
    chapter_plan,
    manuscript_problems,
    visible_text,
)
from evertome.generation.application.etags import check_item_etag, item_etag
from evertome.generation.application.services import BookServices, settings_of
from evertome.generation.application.site import listings, quality
from evertome.generation.application.site.lessons import practice_problems, unguided_editors
from evertome.generation.application.site.pages import read_references
from evertome.generation.domain.design import chapter_ids, chapter_numbers
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import avoid_hits
from evertome.generation.domain.revisions import (
    Kind,
    RevisionError,
    RevisionItem,
    can_rewrite,
    edit_item,
    is_held,
    pick_item,
    set_status_by_human,
)

Candidate = tuple[list[str], str, str, Kind]

KEY_CONFLICT_PREFIX = "出典のキー "


LEDGER_PREFIX = "本文に台帳で使わない言い方"


LEDGER_REQUEST = (
    "台帳の決めごとに合わせて言い換える。引用や製品の画面の文言など、"
    "言い換えると意味が変わる箇所は直さず、理由を報告する"
)


GUIDE_REQUEST = (
    "計算欄のすぐ前か後ろの本文に、どの値を書き換え、何を確かめるかを 1〜2 文で書く。"
    "計算欄の中身と問いは変えない"
)


PLACEHOLDER_REQUEST = (
    "章を書き直し、コードの検証役が動かした出力（verify/<章>/）の値で、伏せ字の出力例・表・図を埋める。"
    "値を作らない。出力例・表・図を消したり、言葉の説明に置き換えたりして片づけない"
)


SET_ASIDE_PROBLEM = "要確認で止まった章：残った指摘を直して合格させる"


SET_ASIDE_REQUEST = (
    "前の試行で直りきらなかった指摘を直す。指摘を直すときに、ほかのところ（リンク・参考文献の列・"
    "出典・前後の段落との食い違い）を崩さない"
)


SET_ASIDE_ERRORS = 6  # 添える指摘の数の上限（検査ごとではなく全部で）


KEY_CONFLICT_REQUEST = (
    "同じ資料なら、どの章でも同じ URL にそろえる。別の資料なら、どれかのキーを変える"
)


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


def check_candidates(services: BookServices, *, pending_review: bool = False) -> list[Candidate]:
    """（直すページ、問題、頼み方、項目の種類）の並び。"""
    paths = services.paths
    design = services.plan.latest_design()
    if design is None:
        return []
    entries = services.ledger.entries()
    verifying = settings_of(services).verify_code
    candidates: list[Candidate] = []
    for chapter_id in chapter_ids(design["outline"]):
        draft = paths.draft_path(chapter_id)
        if draft.is_file():
            if not pending_review:
                for error in quality.approval_errors(
                    paths, chapter_id, chapter_plan(design, chapter_id).detail
                ):
                    candidates.append(
                        (
                            [chapter_id],
                            f"教材 {chapter_id} {error}",
                            "段落と実測値を照合して再査読する",
                            "fix",
                        )
                    )
            for error in listings.verify(
                paths, chapter_id, chapter_plan(design, chapter_id).detail, services.renderer
            ):
                candidates.append(
                    ([chapter_id], error, "掲載例・ファイル・実測出力を照合して修正する", "fix")
                )
            for error in unguided_editors(
                chapter_plan(design, chapter_id).detail, draft.read_text(encoding="utf-8")
            ):
                candidates.append(([chapter_id], error, GUIDE_REQUEST, "fix"))
            for error in practice_problems(
                chapter_plan(design, chapter_id).detail, draft.read_text(encoding="utf-8")
            ):
                candidates.append(
                    (
                        [chapter_id],
                        f"教材 {chapter_id} {error}",
                        "設計の説明と照合し、条件、位置、印を直して再検査する",
                        "fix",
                    )
                )
        for problem in manuscript_problems(paths, chapter_id, entries):
            if problem.startswith((KEY_CONFLICT_PREFIX, LEDGER_PREFIX)):
                continue  # キーごと・決めごとと部ごとにまとめて下で足す
            if PLACEHOLDER_PROBLEM in problem:
                if verifying:  # 検証役つきの章の試行で、動かした値から埋める
                    candidates.append(([chapter_id], problem, PLACEHOLDER_REQUEST, "rewrite"))
                continue  # 検証が切の本では、直す役に消させない
            candidates.append(([chapter_id], problem, "", "fix"))
    candidates += set_aside_candidates(services)
    candidates += ledger_candidates(paths, design, entries)
    for key, pages in sorted(citation_key_conflicts(paths).items()):
        problem = f"出典のキー {key} が、ページによって別の URL を指している（{'、'.join(pages)}）"
        candidates.append((pages, problem, KEY_CONFLICT_REQUEST, "fix"))
    held = blocked_pages(services)
    return [candidate for candidate in candidates if not held.intersection(candidate[0])]


def blocked_pages(services: BookServices) -> set[str]:
    """設計か組み立てが直るまで、原稿だけを直してはいけない章。"""
    progress = services.progress.progress()
    design = services.plan.latest_design() or {}
    return {
        ch.id
        for ch in (progress.pages() if progress else [])
        if review_returns.protected(services, ch, design)
    }


def release_held_items(services: BookServices) -> list[str]:
    """章が直るのを待っていた項目を、採用に戻す（人が採用し直さなくても直す）。"""
    return services.revisions.release_held(blocked_pages(services))


def set_aside_candidates(services: BookServices) -> list[Candidate]:
    """要確認で止まった章を「章を書き直す」候補にする。頼み方に、止まった理由と最後の指摘を書く。"""
    progress = services.progress.progress()
    if progress is None:
        return []
    candidates: list[Candidate] = []
    for chapter in progress.pages():
        if chapter.status != "needs_human" or not can_rewrite(chapter.id):
            continue
        if review_returns.protected(services, chapter, services.plan.latest_design() or {}):
            continue
        lines = [SET_ASIDE_REQUEST, f"止まった理由：{chapter.note}"]
        lines += [f"- {error}" for error in last_review_errors(services, chapter.id)]
        candidates.append(([chapter.id], SET_ASIDE_PROBLEM, "\n".join(lines), "rewrite"))
    return candidates


def last_review_errors(services: BookServices, chapter_id: str) -> list[str]:
    """章のいちばん新しい周の、合格しなかった検査の指摘（場所：問題 → 直し方）。"""
    errors: list[str] = []
    for name in ("content", "citations"):
        review = services.chapter_rounds.latest_round_file(chapter_id, name) or {}
        if review.get("passed", True):
            continue
        for error in review.get("errors", []):
            fix = f" → {error['fix']}" if error.get("fix") else ""
            errors.append(f"{error.get('location', '')}：{error.get('problem', '')}{fix}")
    return errors[:SET_ASIDE_ERRORS]


def import_check_candidates(services: BookServices) -> list[RevisionItem]:
    """機械の検査の誤りを修正項目として足す（はじめから採用）。足した項目を返す。

    もう出てこない誤りの項目（まだ直していないもの）は見送りにする（直ったか、決めごとが変わった）。
    """
    # 検査は全章の原稿と参考文献を読むので、ロックの外で行う（ページ・図は書き出さない）
    return add_check_items(services, check_candidates(services), decline_stale=True)


def import_set_aside_chapters(services: BookServices) -> list[RevisionItem]:
    """要確認で止まった章だけを「章を書き直す」項目として足す（見回りが呼ぶ。#265）。

    機械の検査はすべて回さない。足すのは 1 章 1 回（前に足した項目があれば足さない）。
    """
    found = set_aside_candidates(services)
    if not found:
        return []
    return add_check_items(services, found, decline_stale=False)


def add_check_items(
    services: BookServices, found: list[Candidate], decline_stale: bool
) -> list[RevisionItem]:
    """候補のうち、まだ項目にしていないものを足す（はじめから採用）。"""
    store = services.revisions
    # 今ある項目と比べて足すまでを 1 つのロックで囲む
    # （画面とループが同時に取り込んでも、同じ項目を二重に足さない）
    with store.locked():
        if decline_stale:
            store.decline_stale_checks({(tuple(pages), problem) for pages, problem, _, _ in found})
        known = {
            (tuple(item.pages), item.problem) for item in store.items() if item.source == "check"
        }
        added = []
        for pages, problem, request, kind in found:
            if (tuple(pages), problem) in known:
                continue
            added.append(store.add("check", pages, problem, request=request, kind=kind))
            known.add((tuple(pages), problem))
    return added


def ledger_candidates(paths: BookPaths, design: dict[str, Any], entries: list) -> list[Candidate]:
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
        candidates.append((pages, problem, LEDGER_REQUEST, "fix"))
    return candidates


def revision_summary(services: BookServices) -> dict | None:
    """画面に出す、修正項目の数（項目がまだなければ None）。"""
    paths = services.paths
    if not paths.revision_items_path.exists():
        return None
    store = services.revisions
    counts = store.counts()
    unjudged = len(store.unjudged())
    returned = review_returns.returned_revisions(services)
    stuck = sum(
        item.status == "needs_human" and not is_held(item) and item.id not in returned
        for item in store.items()
    )
    return {
        "counts": counts,
        "unjudged": unjudged,  # 振り分け役がまだ見ていない候補
        "yours": counts["candidate"] - unjudged + stuck,  # あなたの判断待ち
    }


def revision_pages(services: BookServices) -> list[dict[str, str | None]]:
    """修正項目で選べるページ（章・付録・表紙）。設計書がなければ空。

    label は日本語の名前。英語の画面は kind・number・title から名前を作る（#440）。
    """
    design = services.plan.latest_design()
    if design is None:
        return []
    outline = design["outline"]
    pages: list[dict[str, str | None]] = [
        {"id": "index", "label": "表紙", "kind": "cover", "number": None, "title": None}
    ]
    numbers = chapter_numbers(outline)  # 番号は設計書の並び順（#60）
    for part in outline.get("parts", []):
        for chapter in part.get("chapters", []):
            number = numbers[chapter["id"]]
            pages.append(
                {
                    "id": chapter["id"],
                    "label": f"第 {number} 章　{chapter['title']}",
                    "kind": "chapter",
                    "number": str(number),
                    "title": chapter["title"],
                }
            )
    for appendix in outline.get("appendices", []):
        letter = appendix["id"].removeprefix("app")
        pages.append(
            {
                "id": appendix["id"],
                "label": f"付録 {letter}　{appendix['title']}",
                "kind": "appendix",
                "number": letter,
                "title": appendix["title"],
            }
        )
    return pages


def revision_list(services: BookServices, items: list[RevisionItem]) -> list[dict[str, Any]]:
    """画面と API に返す修正項目：中身、画面に出す名前、人が移せる状態、待っているか、印（ETag）。"""
    returned = review_returns.returned_revisions(services)
    return [
        {
            **item.to_json(),
            "waiting": is_held(item) or item.id in returned,
            "etag": item_etag(item),
        }
        for item in items
    ]


def revision_json(services: BookServices, item: RevisionItem) -> dict[str, Any]:
    return revision_list(services, [item])[0]


def revisions_view(services: BookServices) -> dict[str, Any]:
    """修正項目の一覧：項目（古い順）、状態ごとの数、選べるページ。"""
    store = services.revisions
    return {
        "items": revision_list(services, store.items()),
        "counts": store.counts(),
        "pages": revision_pages(services),
    }


def add_human_revision(
    services: BookServices,
    pages: list[str],
    problem: str,
    request: str,
    location: str,
    kind: Kind = "fix",
) -> RevisionItem:
    """画面で人が足す修正項目（はじめから採用）。知らないページは RevisionError。

    kind が rewrite なら、設計書の章を 1 つだけ選ぶ（その章を執筆役が書き直す。#41）。
    """
    known = {page["id"] for page in revision_pages(services)}
    unknown = [page for page in pages if page not in known]
    if unknown:
        raise RevisionError("知らないページ：" + "、".join(unknown))
    return services.revisions.add(
        "human", pages, problem, request=request, location=location, kind=kind
    )


def update_revision(
    services: BookServices,
    item_id: str,
    expected_etag: str,
    *,
    status: str | None = None,
    note: str = "",
    pages: list[str] | None = None,
    location: str | None = None,
    request: str | None = None,
) -> RevisionItem:
    """人が修正項目を直す：中身（ページ・場所・頼み方）と状態。None のものは変えない。

    読んだときの印が今と違えば StaleItemError、知らないページや移れない状態は RevisionError、
    項目がなければ KeyError。全部を確かめてから 1 回で書く（途中までだけ変わることはない）。
    中身を先に書き直し、そのあとで状態を移す（書き直せるかは、今の状態で決まる）。
    """
    known = {page["id"] for page in revision_pages(services)}
    if pages is not None and any(page not in known for page in pages):
        raise RevisionError("知らないページがあります")
    store = services.revisions
    with store.locked():
        items = store.items()
        item = pick_item(items, item_id)
        check_item_etag(item, expected_etag, "修正項目")
        now = now_iso()
        if pages is not None or location is not None or request is not None:
            edit_item(item, pages=pages, location=location, request=request, now=now)
        if status is not None:
            set_status_by_human(item, status, note, now=now)
        store.save(items)
        return item
