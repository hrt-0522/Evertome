"""物差し：何を良しとするか（docs/design/evaluation.md の「中の部品」）。

物差しは項目の並びで、バージョンを持つ。バージョンは項目の名前と基準の文面の指紋なので、基準を
1 文字でも直せば別のバージョンになる（違う物差しの点を比べないため）。分野ごとの物差しは分野の設定に
置く（これから）。
"""

import hashlib
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Criterion:
    """物差しの項目 1 つ。"""

    name: str  # 約束 3 の gen_ai.evaluation.name（例：accuracy）
    description: str  # 何を見て、どうなら良いか（採点役に渡す基準の文面）

    def __post_init__(self) -> None:
        if not self.name or not self.description:
            raise ValueError("物差しの項目には名前と基準が要ります")


@dataclass(frozen=True)
class Rubric:
    name: str
    criteria: tuple[Criterion, ...]

    def __post_init__(self) -> None:
        names = [criterion.name for criterion in self.criteria]
        if not names:
            raise ValueError("物差しに項目がありません")
        if len(set(names)) != len(names):
            raise ValueError("物差しの項目の名前が重なっています")

    @property
    def version(self) -> str:
        """項目の名前と基準の文面の指紋（SHA-256 の頭 12 桁）。"""
        payload = json.dumps(
            {
                "name": self.name,
                "criteria": [[item.name, item.description] for item in self.criteria],
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
