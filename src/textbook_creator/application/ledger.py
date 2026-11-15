"""台帳の候補の自動の振り分け（design.md 5 節）。人に聞くのは、本の多数派に逆らう候補だけにする。

候補の「使ってはいけない言い方」が原稿に何回出てくるかで決める（2026-11-11 本人の決定）。

1. 同じ決めごとの候補が重なっていれば、いちばん新しいものを残し、ほかは却下する。
   決定と同じ決めごとの候補も却下する
2. 正反対の候補（片方の「使ってはいけない言い方」が、もう片方の正しい値に入っている）は、
   原稿ではっきり多いほう（CLEAR_MAJORITY 倍以上）に合わせる。「使ってはいけない言い方」が
   原稿に少ないほうを承認し、もう片方を却下する。差が小さければ、両方とも人に聞く
3. 残りの候補は、
   - 「使ってはいけない言い方」が原稿に出てこない → 承認（これからの揺れを防ぐだけ）
   - 出てくるが、正しい値のほうが原稿にはっきり多い（CLEAR_MAJORITY 倍以上）→ 承認
     （少ないほうを直す修正項目が、機械の検査から自動でできる）
   - それ以外（差が小さい、正しい値のほうが少ない、正しい値が文で数えられない）
   承認するとき、仕上げ・修正で機械が足した決定と矛盾すれば、その決定を却下して置き換える
   （原稿の多数派に合うのは候補のほうなので）。計画と章で決めた決定と矛盾すれば、人に聞く
     → 候補のまま人に聞く。理由をメモに書く

承認したら、機械の検査を取り込む。台帳に反する言い方は、本文を直す修正項目（採用）になり、
直すループが直す。

画面の台帳の手順（承認して取り込む、まとめて承認する、振り分け直す）と、画面に返す台帳の形も
ここに置く。
"""

from collections import defaultdict
from typing import Any

from textbook_creator.application.checks import visible_text
from textbook_creator.application.revisions import import_check_candidates
from textbook_creator.application.services import BookServices
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ledger import (
    REPLACEABLE_ORIGINS,
    LedgerEntry,
    LedgerError,
    all_conflicts,
    normalized,
)
from textbook_creator.domain.triage import CLEAR_MAJORITY, TriageReport, opposite, value_terms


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

        # 2. 正反対の候補は、原稿で多いほうに合わせる
        winners: set[str] = set()
        asked_pairs: set[str] = set()
        for index, first in enumerate(remaining):
            for second in remaining[index + 1 :]:
                if first.status != "candidate" or second.status != "candidate":
                    continue
                if not opposite(first, second):
                    continue
                keep, drop = sorted((first, second), key=counter.avoid_count)
                if counter.avoid_count(drop) < CLEAR_MAJORITY * counter.avoid_count(keep):
                    for entry, other in ((first, second), (second, first)):
                        entry.note = (
                            f"正反対の候補 {other.id} がある。原稿ではどちらの書き方も使われている"
                            f"（{entry.id} が禁じる言い方 {counter.avoid_count(entry)} 回、"
                            f"{other.id} が禁じる言い方 {counter.avoid_count(other)} 回）。"
                            "どちらかを選ぶ"
                        )
                        changed[entry.id] = entry
                    asked_pairs.update({first.id, second.id})
                    continue
                reject(
                    drop,
                    f"正反対の候補 {keep.id} があり、原稿では {keep.id} の書き方のほうが多い"
                    f"（{drop.id} が禁じる言い方が {counter.avoid_count(drop)} 回）",
                )
                winners.add(keep.id)

        # 3. 残りを、原稿での回数で承認するか人に聞くかに分ける
        to_approve: list[str] = []
        for entry in remaining:
            if entry.status != "candidate":
                continue
            if entry.id in asked_pairs:
                report.asked.append(entry.id)
                continue
            avoid = counter.avoid_count(entry)
            value = counter.value_count(entry)
            if (
                avoid == 0
                or entry.id in winners
                or (value is not None and value >= CLEAR_MAJORITY * avoid)
            ):
                to_approve.append(entry.id)
                continue
            phrases = "」「".join(entry.avoid)
            shown_value = (
                f"「{entry.value}」は {value} 回"
                if value is not None
                else "正しい値は書き方の決まりなので回数を比べられない"
            )
            entry.note = (
                f"原稿では「{phrases}」が {avoid} 回使われている（{shown_value}）。"
                "承認すると、本文をこの決めごとに合わせて直す修正項目ができる"
            )
            changed[entry.id] = entry
            report.asked.append(entry.id)

        ledger.update(list(changed.values()))
        for entry_id in to_approve:
            try:
                # 矛盾する決定が仕上げ・修正で機械が足したものだけなら、
                # 原稿の多数派の候補に置き換える（計画と章で決めたことは置き換えない。人に聞く）
                conflicts = ledger.conflicts(entry_id)
                replace = bool(conflicts) and all(
                    conflict.existing.decided_in.startswith(REPLACEABLE_ORIGINS)
                    for conflict in conflicts
                )
                ledger.approve(entry_id, replace=replace)
                report.approved.append(entry_id)
                report.replaced += [conflict.existing.id for conflict in conflicts]
            except LedgerError as error:
                # 決定と矛盾する候補は、人に聞く（承認できない理由をメモに残す）
                _, entry = ledger.find(entry_id)
                entry.note = str(error)
                ledger.update([entry])
                report.asked.append(entry_id)
        return report


# ---- 画面の台帳 ----


def ledger_view(services: BookServices) -> dict[str, Any]:
    """台帳の画面：項目と数。候補には、矛盾する決定を付ける（画面で「取り消して承認する」を出す）。"""
    ledger = services.ledger
    decided = [entry for entry in ledger.all_entries() if entry.status == "decided"]

    def view(entry: LedgerEntry) -> dict[str, Any]:
        data = entry.model_dump()
        if entry.status == "candidate":
            data["conflicts"] = [
                {
                    "id": conflict.existing.id,
                    "subject": conflict.existing.subject,
                    "value": conflict.existing.value,
                    "reason": conflict.reason,
                }
                for conflict in all_conflicts(entry, decided)
            ]
        return data

    return {
        "entries": [view(entry) for entry in ledger.all_entries()],
        "counts": ledger.counts(),
    }


def approve_and_import(services: BookServices, entry_id: str, replace: bool = False) -> None:
    """承認して、本文がその決めごとに反していれば、直す修正項目（採用）を足す。

    replace なら、矛盾する決定を取り消して（却下にして）承認する。
    """
    services.ledger.approve(entry_id, replace=replace)
    import_check_candidates(services)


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
