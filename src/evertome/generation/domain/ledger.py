"""決めごと台帳：ぶれてはいけないことだけを小さく持ち、執筆に必ず見せる（docs/design/decision-ledger.md）。

- 最初の形は設計書の用語集と本全体の決まりから作る
- 章が合格したときだけ、その章の最後の周の候補を入れる。入れる前に既にある項目と照らし、
  矛盾したら入れずに conflicts.md に残す（食い違いを、生まれたその場で見つける）
- 「使ってはいけない言い方」は、機械の検査が本文と図から文字列で探す
- 台帳は全フェーズで 1 つ。項目には状態がある。決定（decided）だけを機械の検査と役が守る。
  仕上げと修正から来たものは候補（candidate）として入れ、すぐに振り分けで決定か却下にする（人に聞かない）。
  却下したもの（rejected）も残し、同じ候補をまた足さない
"""

from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field

LedgerKind = Literal["用語", "定義", "数値", "バージョン", "名前", "命名の規則", "表記"]


class LedgerCandidate(BaseModel):
    """執筆がその章で決めたこと（台帳に入れる候補）。"""

    kind: LedgerKind = Field(
        description="種類。用語・定義・数値・バージョン・名前（API や関数、製品）・命名の規則・表記"
    )
    subject: str = Field(
        description="何についての決めごとか（例：用語「メモリ」、CodeBuild のバージョン）"
    )
    value: str = Field(description="この本での正しい書き方・値")
    avoid: list[str] = Field(
        default_factory=list,
        description="使ってはいけない言い方（揺れの候補）。本文にそのまま出てはいけない文字列だけを書く",
    )
    basis: str = Field(description="根拠。資料のキーか URL、または決めた理由")


LedgerStatus = Literal["decided", "candidate", "rejected"]


class LedgerEntry(LedgerCandidate):
    decided_in: str = Field(description="決めた章の ID。計画で決めたものは「計画」")
    id: str = Field(default="", description="台帳の中の番号（L001 など）。保存するときに振る")
    status: LedgerStatus = Field(
        default="decided",
        description=(
            "decided：決定（機械の検査とすべての役が守る）。candidate：候補（振り分けで決まるまで使わない）。"
            "rejected：人が却下した（同じ候補をまた足さないために残す）"
        ),
    )
    note: str = Field(
        default="",
        description="候補を人に回した理由や、自動で決めた理由（画面に出す）",
    )


PLAN_DECIDED = "計画"


class LedgerError(ValueError):
    """人の操作（承認・却下・書き換え）が今の台帳では行えない。"""


def initial_entries(outline: dict[str, Any]) -> list[LedgerEntry]:
    entries = [
        LedgerEntry(
            kind="用語",
            subject=term["term"],
            value=term["term"],
            basis=f"設計書の用語集：{term['definition']}（初出 {term['first_chapter']}）",
            decided_in=PLAN_DECIDED,
        )
        for term in outline.get("glossary", [])
    ]
    entries += [
        LedgerEntry(
            kind="表記",
            subject=f"本全体の決まり {number}",
            value=convention,
            basis="設計書の本全体の決まり",
            decided_in=PLAN_DECIDED,
        )
        for number, convention in enumerate(outline.get("conventions", []), start=1)
    ]
    return entries


def normalized(text: str) -> str:
    return "".join(text.split()).casefold()


def follow_plan(entries: list[LedgerEntry], planned: list[LedgerEntry]) -> list[LedgerEntry]:
    """計画で決めた項目を、いまの設計に合わせた台帳。

    人が差し替えた値（note がある）と、章・仕上げ・修正で決めた項目は変えない。
    設計から消えた項目は外す。足す項目がほかの決定と矛盾するときは、足さない。
    """

    def key(entry: LedgerEntry) -> tuple[str, str]:
        return entry.kind, normalized(entry.subject)

    waiting = {key(entry): entry for entry in planned}
    followed = []
    for entry in entries:
        if entry.decided_in != PLAN_DECIDED or entry.status != "decided":
            followed.append(entry)
            continue
        plan = waiting.pop(key(entry), None)
        if entry.note:
            followed.append(entry)
        elif plan:
            avoid = [phrase for phrase in entry.avoid if phrase not in plan.value]
            followed.append(
                entry.model_copy(update=dict(value=plan.value, basis=plan.basis, avoid=avoid))
            )
    decided = [entry for entry in followed if entry.status == "decided"]
    for plan in waiting.values():
        if not is_duplicate(plan, followed) and find_conflict(plan, decided) is None:
            followed.append(plan)
    return followed


@dataclass(frozen=True)
class Conflict:
    candidate: LedgerCandidate
    existing: LedgerEntry
    reason: str


def find_conflict(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> Conflict | None:
    for entry in entries:
        same_subject = entry.kind == candidate.kind and normalized(entry.subject) == normalized(
            candidate.subject
        )
        if same_subject and normalized(entry.value) != normalized(candidate.value):
            return Conflict(candidate, entry, "同じ決めごとに、違う値が決まっている")
        if candidate.value in entry.avoid:
            return Conflict(candidate, entry, "この値は、台帳で使ってはいけない言い方になっている")
        if entry.value in candidate.avoid:
            return Conflict(candidate, entry, "台帳の正しい値を、使ってはいけない言い方にしている")
    return None


def all_conflicts(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> list[Conflict]:
    """候補と矛盾する決定をすべて返す。

    find_conflict の 3 つに加えて、決定の正しい値の中に、候補が使ってはいけないとする言い方が
    入っているもの（「資格情報（書き込みの資格情報…）」と、資格情報を禁じる候補など）も矛盾とする。
    """
    found = []
    for entry in entries:
        conflict = find_conflict(candidate, [entry])
        if conflict is None and any(phrase and phrase in entry.value for phrase in candidate.avoid):
            conflict = Conflict(
                candidate, entry, "台帳の正しい値に、この候補が使ってはいけない言い方が入っている"
            )
        if conflict is not None:
            found.append(conflict)
    return found


# 決定を置き換えてよい出どころ（計画と実行の章で決めたことは、人が置き換えるときだけ変える）
FINISH_ORIGIN = "仕上げ"
REPLACEABLE_ORIGINS = (FINISH_ORIGIN, "修正")


def is_duplicate(candidate: LedgerCandidate, entries: list[LedgerEntry]) -> bool:
    return any(
        entry.kind == candidate.kind
        and normalized(entry.subject) == normalized(candidate.subject)
        and normalized(entry.value) == normalized(candidate.value)
        for entry in entries
    )


def avoid_hits(text: str, entries: list[LedgerEntry]) -> list[tuple[str, LedgerEntry]]:
    return [
        (phrase, entry)
        for entry in entries
        for phrase in entry.avoid
        if phrase.strip() and phrase in text
    ]


def render_ledger(entries: list[LedgerEntry]) -> str:
    """執筆と内容精査のプロンプトに入れる形。"""
    if not entries:
        return "（まだ項目はありません）"
    lines = [
        "| 種類 | 何について | 正しい値 | 使ってはいけない言い方 | 決めた章 |",
        "|---|---|---|---|---|",
    ]
    for entry in entries:
        avoid = "、".join(entry.avoid) or "—"
        lines.append(
            f"| {entry.kind} | {entry.subject} | {entry.value} | {avoid} | {entry.decided_in} |"
        )
    return "\n".join(lines)


# ---- 台帳の操作の規則 ----
# 読み書きは application/records.py の Ledger が、保存の約束を通して行う


def number_new_entries(entries: list[LedgerEntry]) -> None:
    """ID のない項目に、続きの番号（L001 から）を振る。"""
    numbers = [int(entry.id[1:]) for entry in entries if entry.id[1:].isdigit()]
    next_number = max(numbers, default=0) + 1
    for entry in entries:
        if not entry.id:
            entry.id = f"L{next_number:03d}"
            next_number += 1


def merge_candidates(
    entries: list[LedgerEntry],
    decided_in: str,
    candidates: list[LedgerCandidate],
    status: LedgerStatus = "decided",
) -> tuple[list[LedgerEntry], list[Conflict]]:
    """候補を entries に足す。足した項目と、決定した項目と矛盾したものを返す。

    status が decided なら決定として（実行で章が合格したとき）入れ、矛盾したものは入れない。
    candidate なら候補として（仕上げ・修正。振り分けで決まるまで使わない）入れ、
    矛盾したものも候補に入れて理由をメモする（決定のほうが原稿の多数派に合わないこともあるので、
    振り分けで決める。docs/design/decision-ledger.md）。決定・候補・却下のどれかと同じものは足さない。
    """
    decided = [entry for entry in entries if entry.status == "decided"]
    added: list[LedgerEntry] = []
    conflicts: list[Conflict] = []
    for candidate in candidates:
        if is_duplicate(candidate, entries):
            continue
        conflict = find_conflict(candidate, decided)
        note = ""
        if conflict is not None:
            conflicts.append(conflict)
            if status == "decided":
                continue
            existing = conflict.existing
            note = f"{existing.id}（{existing.value}）と矛盾する。{conflict.reason}"
        entry = LedgerEntry(
            **candidate.model_dump(), decided_in=decided_in, status=status, note=note
        )
        entries.append(entry)
        added.append(entry)
        if status == "decided":
            decided.append(entry)
    return added, conflicts


def find_entry(entries: list[LedgerEntry], entry_id: str) -> LedgerEntry:
    for entry in entries:
        if entry.id == entry_id:
            return entry
    raise KeyError(entry_id)


def decided_conflicts(entries: list[LedgerEntry], entry: LedgerEntry) -> list[Conflict]:
    """項目と矛盾する決定。"""
    return all_conflicts(entry, [other for other in entries if other.status == "decided"])


def approve_entry(entries: list[LedgerEntry], entry_id: str, replace: bool = False) -> LedgerEntry:
    """候補を決定にする。

    決定した項目と矛盾していれば、replace でなければ承認しない（先に書き換えるか却下する）。
    replace なら、矛盾する決定を却下にして（この候補に置き換えたとメモする）承認する。
    """
    entry = find_entry(entries, entry_id)
    if entry.status != "candidate":
        raise LedgerError(f"{entry_id} は候補ではない")
    conflicts = decided_conflicts(entries, entry)
    if conflicts and not replace:
        conflict = conflicts[0]
        raise LedgerError(
            f"{entry_id} は {conflict.existing.id}（{conflict.existing.subject}：「"
            f"{conflict.existing.value}」）と矛盾する。{conflict.reason}"
        )
    for conflict in conflicts:
        conflict.existing.status = "rejected"
        conflict.existing.note = f"{entry_id}（「{entry.value}」）に置き換えた"
    entry.status = "decided"
    entry.note = ""
    return entry


def reject_entry(entries: list[LedgerEntry], entry_id: str, note: str = "") -> LedgerEntry:
    entry = find_entry(entries, entry_id)
    if entry.status != "candidate":
        raise LedgerError(f"{entry_id} は候補ではない")
    entry.status = "rejected"
    if note:
        entry.note = note
    return entry


def edit_entry(
    entries: list[LedgerEntry],
    entry_id: str,
    subject: str | None = None,
    value: str | None = None,
    avoid: list[str] | None = None,
) -> LedgerEntry:
    """候補を承認する前に直す（広すぎる「使ってはいけない言い方」を削るなど）。"""
    entry = find_entry(entries, entry_id)
    if entry.status != "candidate":
        raise LedgerError(f"{entry_id} は候補ではない（決定した項目は画面からは変えない）")
    if subject is not None:
        entry.subject = subject.strip() or entry.subject
    if value is not None:
        if not value.strip():
            raise LedgerError("正しい値が空")
        entry.value = value.strip()
    if avoid is not None:
        entry.avoid = [phrase.strip() for phrase in avoid if phrase.strip()]
    return entry


def replace_decided(
    entries: list[LedgerEntry], entry_id: str, value: str, avoid: list[str] | None
) -> tuple[LedgerEntry, bool]:
    """人が決定の値を差し替える（#58）。返すのは（差し替えた項目、前の値を避ける言い方にしたか）。

    前の値は「使ってはいけない言い方」に足し、機械の検査が本文から探せるようにする。前の値が
    新しい値の中に入っているとき（「エージェント」→「AI エージェント」）は、新しい値まで
    引っかかるので足さない（呼ぶ側が、そろえる修正項目を別に足す）。
    """
    entry = find_entry(entries, entry_id)
    if entry.status != "decided":
        raise LedgerError(f"{entry_id} は決定ではない（候補は承認・書き換えで決める）")
    value = value.strip()
    if not value:
        raise LedgerError("新しい値が空")
    old = entry.value
    if normalized(value) == normalized(old):
        raise LedgerError("今の値と同じ")
    phrases = [phrase.strip() for phrase in (entry.avoid if avoid is None else avoid)]
    phrases = [phrase for phrase in phrases if phrase and phrase != value]
    inside = [phrase for phrase in phrases if phrase in value]
    if inside:
        raise LedgerError(
            f"使ってはいけない言い方「{'」「'.join(inside)}」が、新しい値の中に入っている"
        )
    old_avoided = old not in value
    if old_avoided and old not in phrases:
        phrases.append(old)
    replaced = entry.model_copy(update={"value": value, "avoid": phrases})
    others = [other for other in entries if other.status == "decided" and other.id != entry_id]
    for other in others:
        if normalized(other.value) == normalized(value):
            raise LedgerError(f"{other.id}（{other.subject}）と同じ値になる")
    conflicts = all_conflicts(replaced, others)
    if conflicts:
        conflict = conflicts[0]
        raise LedgerError(
            f"{conflict.existing.id}（{conflict.existing.subject}）と矛盾する：{conflict.reason}"
        )
    entry.value, entry.avoid = value, phrases
    entry.note = f"人が差し替えた（前の値：{old}）"
    return entry, old_avoided


def replace_changed(entries: list[LedgerEntry], changed: list[LedgerEntry]) -> list[LedgerEntry]:
    """自動の振り分けが変えた項目（状態とメモ）で置き換えた一覧。"""
    by_id = {entry.id: entry for entry in changed}
    return [by_id.get(entry.id, entry) for entry in entries]


def count_entries(entries: list[LedgerEntry]) -> dict[str, int]:
    counts = {"decided": 0, "candidate": 0, "rejected": 0}
    for entry in entries:
        counts[entry.status] += 1
    return counts
