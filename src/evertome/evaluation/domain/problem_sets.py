"""問題のセット：モデルや設定を比べるための、決まった要件書（docs/design/evaluation.md、#523）。

バージョンを持ち、一度使ったバージョンは書き換えない（比べられなくなるため）。足すときは新しい
バージョンにする。中身の指紋（digest）を控えと照らして、書き換えを見つける。

評価の基盤は要件書の項目の形を知らない（分野の設定が決める）。中身はそのまま生成の側に渡し、
形の検査は生成の側（要件書の確定）がする。
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

REF_PATTERN = re.compile(r"^([a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?)@([1-9][0-9]{0,3})$")


class ProblemSetError(ValueError):
    """問題のセットの名前の誤り・見つからない・書き換えられている。"""


class ProblemSetMissingError(ProblemSetError):
    """その名前とバージョンの問題のセットがない。"""


def parse_ref(ref: str) -> tuple[str, int]:
    """「<id>@<バージョン>」を分ける（例：git-basics@1）。形が違えば ProblemSetError。"""
    found = REF_PATTERN.match(ref)
    if found is None:
        raise ProblemSetError(
            f"問題のセットは「英小文字・数字・ハイフンの名前@バージョンの番号」で書いてください：{ref}"
        )
    return found.group(1), int(found.group(2))


def digest_of(content: Mapping[str, Any]) -> str:
    """中身の指紋（キーを並べた JSON の SHA-256）。空白や並び順では変わらない。"""
    text = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ProblemSet:
    id: str
    version: int
    title: str
    description: str
    requirements: Mapping[str, Any]  # 要件書（分野の設定の形のまま）
    digest: str

    @property
    def ref(self) -> str:
        return f"{self.id}@{self.version}"


class ProblemSetLibrary(Protocol):
    def list(self) -> list[ProblemSet]: ...

    def get(self, ref: str) -> ProblemSet:
        """見つからなければ ProblemSetMissingError、書き換えられていれば ProblemSetError。"""
        ...
