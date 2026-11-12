"""台帳の候補の振り分けで使う規則（多数派とみなす倍率、正反対の候補の見分け方）。

振り分けの手順は application/ledger.py。
"""

import re
from dataclasses import dataclass, field

from textbook_creator.domain.ledger import LedgerEntry

COUNTABLE_VALUE_LENGTH = 20  # 正しい値がこれより短い語なら、原稿での回数を数えて比べる


# はっきり多いと言える差。これより差が小さければ、書き分けている
# （意味が違う）かもしれないので人に聞く
# （例：「利用者」323 回と「お客様」253 回は、題材の場面で使い分けている）
CLEAR_MAJORITY = 2


@dataclass
class TriageReport:
    approved: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    asked: list[str] = field(default_factory=list)  # 人に聞くもの（候補のまま）
    replaced: list[str] = field(default_factory=list)  # 承認した候補に置き換えた決定

    def summary(self) -> str:
        text = (
            f"台帳の候補：自動で承認 {len(self.approved)} 件、"
            f"重複・正反対で却下 {len(self.rejected)} 件、人に聞く {len(self.asked)} 件"
        )
        if self.replaced:
            text += f"（原稿の多数派に合わない決定 {len(self.replaced)} 件を置き換えた）"
        return text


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
