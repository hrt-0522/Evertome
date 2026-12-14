"""設定のバージョン（約束 1 のバージョンの印の 1 つ。#512、ADR 0097）。

本づくりの結果を左右する設定（役ごとのモデル・指示の文面・上限・役が使える道具とスキル・本ごとの
動きの設定）を、決まった順に並べた JSON の指紋にする。評価で「どの設定が良いか」を比べるとき、
1 つでも抜けると違う設定を同じバージョンとして比べてしまうので、迷うものは入れる側に倒す。
道具のバージョン（service.version）は別に持つ（コードの直しは指示の文面と別に効くため）。
分野の設定ができたら、ここに足す。
"""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

# 指紋を作る JSON の形のバージョン。並べ方や項目を変えたら上げる（前と同じ指紋にならないように）
SCHEMA = 1
VERSION_LENGTH = 12  # SHA-256 の頭 12 桁


def canonical_json(document: dict[str, Any]) -> str:
    """キーを並べ、空白を入れない JSON（同じ中身なら同じ文字列）。"""
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def fingerprint_text(*texts: str) -> str:
    """文字列の並びの指紋（SHA-256 の頭 12 桁）。"""
    digest = hashlib.sha256()
    for text in texts:
        digest.update(text.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()[:VERSION_LENGTH]


@dataclass(frozen=True)
class ConfigSnapshot:
    """設定のバージョンの元。version はここから決まる。"""

    models: dict[str, str]  # 役の名前 → モデルの ID
    instructions: str  # 役への指示の文面の指紋
    limits: dict[str, Any]  # 試行・周の上限など
    roles: list[dict[str, Any]]  # 役ごとの道具・スキル・ターンと費用の上限など（名前で並べる）
    book: dict[str, Any] = field(default_factory=dict)  # 本ごとの動きの設定（コードの検証など）

    def document(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "models": dict(sorted(self.models.items())),
            "instructions": self.instructions,
            "limits": self.limits,
            "roles": sorted(self.roles, key=canonical_json),
            "book": self.book,
        }

    @property
    def version(self) -> str:
        return fingerprint_text(canonical_json(self.document()))

    @classmethod
    def from_document(cls, document: dict[str, Any]) -> "ConfigSnapshot":
        if document.get("schema") != SCHEMA:
            raise ValueError(f"知らない設定のバージョンの形です：{document.get('schema')}")
        return cls(
            models=document["models"],
            instructions=document["instructions"],
            limits=document["limits"],
            roles=document["roles"],
            book=document.get("book", {}),
        )
