"""決めごと台帳：ぶれてはいけないことだけを小さく持ち、執筆に必ず見せる（design.md 5 節）。

- 最初の形は設計書の用語集と本全体の決まりから作る
- 章が合格したときだけ、その章の最後の周の候補を入れる。入れる前に既にある項目と照らし、
  矛盾したら入れずに conflicts.md に残す（食い違いを、生まれたその場で見つける）
- 「使ってはいけない言い方」は、機械の検査が本文と図から文字列で探す
- 台帳は全フェーズで 1 つ。項目には状態がある。決定（decided）だけを機械の検査と役が守る。
  仕上げと修正から来たものは候補（candidate）として入れ、人が承認したら決定にする。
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
    subject: str = Field(description="何についての決めごとか（例：用語「メモリ」、CodeBuild の版）")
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
            "decided：決定（機械の検査とすべての役が守る）。candidate：候補（人が承認するまで使わない）。"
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
REPLACEABLE_ORIGINS = ("仕上げ", "修正")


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
