"""台帳の候補の振り分けで使う規則（多数派とみなす倍率、正反対の候補の見分け方）。

振り分けの手順は application/ledger.py。
"""

import re
from dataclasses import dataclass, field

from evertome.generation.domain.ledger import LedgerEntry, LedgerKind
from evertome.generation.domain.node_notes import Note, note

COUNTABLE_VALUE_LENGTH = 20  # 正しい値がこれより短い語なら、原稿での回数を数えて比べる


# はっきり多いと言える差。候補の「使ってはいけない言い方」が正しい値のこれ倍以上なら、
# 本の多数派に逆らう候補として却下する。差が小さければ、決め打ちで統一する（人には聞かない）
CLEAR_MAJORITY = 2


# 書き方の決めごと。仕上げが足せるのは、いま本の中で実際にぶれているものだけ（ADR 0130）
WORDING_KINDS: tuple[LedgerKind, ...] = ("用語", "名前", "命名の規則", "表記")


@dataclass
class TriageReport:
    approved: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    replaced: list[str] = field(default_factory=list)  # 承認した候補に置き換えた決定

    def note(self) -> Note:
        replaced = note("triage_replaced", count=len(self.replaced)) if self.replaced else ""
        return note(
            "triage", approved=len(self.approved), rejected=len(self.rejected), replaced=replaced
        )

    def summary(self) -> str:
        return self.note().text()


def value_terms(value: str) -> list[str] | None:
    """正しい値を、数えられる語に分ける。文（説明）なら None。"""
    bare = re.sub(r"（[^（）]*）|\([^()]*\)", "", value).strip()
    if not bare or any(mark in bare for mark in ("。", "「", "（", "(")):
        return None
    terms = [term.strip() for term in re.split(r"[、／・,]", bare)]
    terms = [term for term in terms if term]
    if not terms or any(len(term) > COUNTABLE_VALUE_LENGTH for term in terms):
        return None
    return terms


def opposite(first: LedgerEntry, second: LedgerEntry) -> bool:
    """片方が禁じる言い方を、もう片方が正しい書き方として挙げている。"""
    return any(
        phrase.strip() and phrase.strip() in other.value
        for entry, other in ((first, second), (second, first))
        for phrase in entry.avoid
    )
