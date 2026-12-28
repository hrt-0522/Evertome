"""台帳の候補の自動の振り分け（docs/design/decision-ledger.md）。

人には聞かず、振り分けで決め切る（#47 の A1）。

台帳の決定が正。用語・呼び方は人が決めることではなく、統一されていればよい（2026-11-18）。
候補の「使ってはいけない言い方」が原稿に何回出てくるかで決める（2026-11-11 本人の決定）。

1. 同じ決めごとの候補が重なっていれば、いちばん新しいものを残し、ほかは却下する。
   決定と同じ決めごとの候補も却下する
2. 正反対の候補（片方の「使ってはいけない言い方」が、もう片方の正しい値に入っている）は、
   「使ってはいけない言い方」が原稿に少ないほうを承認し、もう片方を却下する（差が小さくても決める）
3. 残りの候補は、
   - 仕上げが足した書き方の決まりで、「使ってはいけない言い方」が原稿に 1 回も出てこない → 却下する
     （いまぶれていないことを先回りして禁じると、決まりが増え、合格した章を落とす。ADR 0130）
   - 正しい値が数えられ、「使ってはいけない言い方」のほうが原稿にはっきり多い（CLEAR_MAJORITY 倍
     以上）→ 却下する（本の多数派の書き方を残す）
   - それ以外 → 承認する（差が小さければ、少ないほうを直す修正項目が機械の検査からできる）
   承認するとき、仕上げ・修正で機械が足した決定と矛盾すれば、その決定を却下して置き換える
   （原稿の多数派に合うのは候補のほうなので）。計画と章で決めた決定と矛盾すれば、決定が勝ち、
   候補を却下する

承認したら、機械の検査を取り込む。台帳に反する言い方は、本文を直す修正項目（採用）になり、
直すループが直す。

画面の台帳の手順（承認して取り込む、まとめて承認する、振り分け直す）と、画面に返す台帳の形も
ここに置く。
"""

from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from evertome.generation.application.checks import visible_text
from evertome.generation.application.etags import check_item_etag, item_etag
from evertome.generation.application.revisions import import_check_candidates
from evertome.generation.application.services import BookServices
from evertome.generation.domain.design import chapter_ids
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.ledger import (
    FINISH_ORIGIN,
    REPLACEABLE_ORIGINS,
    LedgerEntry,
    LedgerError,
    all_conflicts,
    normalized,
)
from evertome.generation.domain.triage import (
    CLEAR_MAJORITY,
    WORDING_KINDS,
    TriageReport,
    opposite,
    value_terms,
)


class PhraseCounter:
    """原稿（本文と図）の見える文字で、言い方が何回出てくるか。"""

    def __init__(self, paths: BookPaths) -> None:
        sources = sorted(paths.manuscript_dir.glob("*/draft.html")) + sorted(
            paths.figures_dir.glob("*.html")
        )
        self.texts = [visible_text(path.read_text(encoding="utf-8")) for path in sources]

    def count(self, phrase: str) -> int:
        phrase = phrase.strip()
        return sum(text.count(phrase) for text in self.texts) if phrase else 0

    def avoid_count(self, entry: LedgerEntry) -> int:
        return sum(self.count(phrase) for phrase in entry.avoid)

    def value_count(self, entry: LedgerEntry) -> int | None:
        """正しい値の回数。値が文（説明）で数えられなければ None。

        値が「許可リスト、拒否リスト（補足）」のように語を並べたものなら、
        括弧の補足を外し、並んだ語それぞれの回数を足す。
        """
        terms = value_terms(entry.value)
        if terms is None:
            return None
        return sum(self.count(term) for term in terms)


def triage_candidates(services: BookServices) -> TriageReport:
    # 台帳を読んで判断し、書き戻すまでを 1 つのロックで囲む（そのあいだに画面で承認された候補を、
    # 古い判断で上書きしないため）
    with services.ledger.locked():
        paths = services.paths
        ledger = services.ledger
        entries = ledger.all_entries()
        counter = PhraseCounter(paths)
        report = TriageReport()
        changed: dict[str, LedgerEntry] = {}

        def reject(entry: LedgerEntry, note: str) -> None:
            entry.status, entry.note = "rejected", note
            changed[entry.id] = entry
            report.rejected.append(entry.id)

        decided = [entry for entry in entries if entry.status == "decided"]
        candidates = [entry for entry in entries if entry.status == "candidate"]

        # 1. 重なり：決定と同じ決めごと、候補どうしで同じ決めごと
        decided_subjects = {(entry.kind, normalized(entry.subject)) for entry in decided}
        by_subject: dict[tuple[str, str], list[LedgerEntry]] = defaultdict(list)
        for entry in candidates:
            key = (entry.kind, normalized(entry.subject))
            if key in decided_subjects:
                reject(entry, "同じ決めごとが、もう決定になっている")
            else:
                by_subject[key].append(entry)
        remaining = []
        for group in by_subject.values():
            *older, newest = group
            for entry in older:
                reject(entry, f"同じ決めごとの候補 {newest.id} と重なっていた")
            remaining.append(newest)

        # 2. 正反対の候補は、原稿で多いほうに合わせる（差が小さくても決める。人に聞かない）
        winners: set[str] = set()
        for index, first in enumerate(remaining):
            for second in remaining[index + 1 :]:
                if first.status != "candidate" or second.status != "candidate":
                    continue
                if not opposite(first, second):
                    continue
                keep, drop = sorted((first, second), key=counter.avoid_count)
                reject(
                    drop,
                    f"正反対の候補 {keep.id} があり、原稿では {keep.id} の書き方のほうが多いか同じ"
                    f"（{drop.id} が禁じる言い方が {counter.avoid_count(drop)} 回、"
                    f"{keep.id} が禁じる言い方が {counter.avoid_count(keep)} 回）",
                )
                winners.add(keep.id)

        # 3. 残りは、原稿の多数派に逆らうものだけ却下し、ほかは承認する
        to_approve: list[str] = []
        for entry in remaining:
            if entry.status != "candidate":
                continue
            avoid = counter.avoid_count(entry)
            if (
                avoid == 0
                and entry.kind in WORDING_KINDS
                and entry.decided_in.startswith(FINISH_ORIGIN)
            ):
                reject(entry, "いまの原稿ではぶれていない。書き方の決まりを先回りして増やさない")
                continue
            value = counter.value_count(entry)
            against_majority = (
                entry.id not in winners
                and value is not None
                and avoid > 0
                and avoid >= CLEAR_MAJORITY * max(value, 1)
            )
            if against_majority:
                phrases = "」「".join(entry.avoid)
                reject(
                    entry,
                    f"原稿では「{phrases}」が {avoid} 回使われている"
                    f"（「{entry.value}」は {value} 回）。"
                    "本の多数派の書き方を残し、台帳に入れなかった",
                )
                continue
            to_approve.append(entry.id)

        ledger.update(list(changed.values()))
        for entry_id in to_approve:
            try:
                # 矛盾する決定が仕上げ・修正で機械が足したものだけなら、
                # 原稿の多数派の候補に置き換える（計画と章で決めたことは置き換えない。決定が勝つ）
                conflicts = ledger.conflicts(entry_id)
                replace = bool(conflicts) and all(
                    conflict.existing.decided_in.startswith(REPLACEABLE_ORIGINS)
                    for conflict in conflicts
                )
                ledger.approve(entry_id, replace=replace)
                report.approved.append(entry_id)
                report.replaced += [conflict.existing.id for conflict in conflicts]
            except LedgerError as error:
                # 台帳の決定が正。矛盾する候補は却下する
                _, entry = ledger.find(entry_id)
                entry.status, entry.note = (
                    "rejected",
                    f"台帳の決定と矛盾する（決定が勝つ）。{error}",
                )
                ledger.update([entry])
                report.rejected.append(entry_id)
        return report


# ---- 画面の台帳 ----


def ledger_entry_json(entry: LedgerEntry, decided: list[LedgerEntry]) -> dict[str, Any]:
    """画面と API に返す決めごと：中身、印（ETag）、矛盾する決定（候補だけ。画面で
    「取り消して承認する」を出す）。"""
    conflicts = all_conflicts(entry, decided) if entry.status == "candidate" else []
    return {
        **entry.model_dump(),
        "etag": item_etag(entry),
        "conflicts": [
            {
                "id": conflict.existing.id,
                "subject": conflict.existing.subject,
                "value": conflict.existing.value,
                "reason": conflict.reason,
            }
            for conflict in conflicts
        ],
    }


def ledger_view(services: BookServices) -> dict[str, Any]:
    """台帳の一覧：決めごと（番号の順）と状態ごとの数。"""
    ledger = services.ledger
    entries = ledger.all_entries()
    decided = [entry for entry in entries if entry.status == "decided"]
    return {
        "entries": [ledger_entry_json(entry, decided) for entry in entries],
        "counts": ledger.counts(),
    }


def find_entry_json(services: BookServices, entry_id: str) -> dict[str, Any]:
    """決めごとを 1 つ（なければ KeyError）。"""
    entries, entry = services.ledger.find(entry_id)
    return ledger_entry_json(entry, [item for item in entries if item.status == "decided"])


@contextmanager
def unchanged_entry(services: BookServices, entry_id: str, expected_etag: str) -> Iterator[None]:
    """読んだときの印が今の決めごとと合うかを確かめ、中の操作が終わるまで台帳を握る
    （確かめたあとに、振り分けやほかの入口が書き換えることはない）。

    なければ KeyError、合わなければ StaleItemError（どちらも何も変えていない）。
    """
    with services.ledger.locked():
        _, entry = services.ledger.find(entry_id)
        check_item_etag(entry, expected_etag, "決めごと")
        yield


def approve_and_import(
    services: BookServices, entry_id: str, replace: bool = False
) -> tuple[LedgerEntry, int]:
    """承認して、本文がその決めごとに反していれば、直す修正項目（採用）を足す。

    replace なら、矛盾する決定を取り消して（却下にして）承認する。
    返すのは（承認した決めごと、足した修正項目の数）。
    """
    entry = services.ledger.approve(entry_id, replace=replace)
    return entry, len(import_check_candidates(services))


def approve_all_candidates(services: BookServices) -> tuple[int, int, int]:
    """残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。

    返すのは（承認した数、残した数、足した修正項目の数）。
    """
    ledger = services.ledger
    approved, held = 0, 0
    # 候補を読んでから書き戻すまでを 1 つのロックで囲む（メモを書くあいだに、画面のほかの操作が
    # 同じ項目を変えても上書きしないため）
    with ledger.locked():
        for entry in ledger.candidates():
            try:
                ledger.approve(entry.id)
                approved += 1
            except LedgerError as error:
                _, kept = ledger.find(entry.id)
                kept.note = str(error)
                ledger.update([kept])
                held += 1
    added = import_check_candidates(services)
    return approved, held, len(added)


def triage_and_import(services: BookServices) -> tuple[TriageReport, int]:
    """候補を振り分け直し、機械の検査を取り込む。返すのは（振り分けの報告、足した修正項目の数）。"""
    report = triage_candidates(services)
    added = import_check_candidates(services)
    return report, len(added)


def replace_and_align(
    services: BookServices, entry_id: str, value: str, avoid: list[str] | None
) -> int:
    """人が決定の値を差し替え、本文全体をそろえる修正項目（採用）を足す（#58）。足した数を返す。

    前の値を「使ってはいけない言い方」にできたときは、機械の検査が本文から探して足す。
    前の値が新しい値の中に入っているときは探せないので、前の値のままの章に 1 件足す。
    """
    entry, old, old_avoided = services.ledger.replace(entry_id, value, avoid)
    added = len(import_check_candidates(services))
    if old_avoided:
        return added
    design = services.plan.latest_design()
    pages = []
    for chapter_id in chapter_ids(design["outline"]) if design else []:
        draft = services.paths.draft_path(chapter_id)
        if not draft.exists():
            continue
        text = visible_text(draft.read_text(encoding="utf-8"))
        # 新しい値の中の前の値は数えない（もうそろっている）
        if text.count(old) > text.count(entry.value) * entry.value.count(old):
            pages.append(chapter_id)
    if pages:
        services.revisions.add(
            "human",
            pages,
            f"台帳 {entry.id}（{entry.subject}）の値を「{old}」から「{entry.value}」に差し替えた。"
            f"本文に「{old}」のままのところがある",
            request=(
                f"本文の「{old}」を「{entry.value}」にそろえる（もう「{entry.value}」と"
                f"書いてあるところはそのまま。{entry.subject}とは別の意味の「{old}」は変えない）"
            ),
        )
        added += 1
    return added
