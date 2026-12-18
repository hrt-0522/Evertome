"""役ごとのモデルと、本ごとの「モデルの組み合わせ」（仕様書 12.11、#521）。

本の途中で変わらないよう、バージョンを固定した名前で書く。組み合わせは本を作るときに決め
（book.json の model_lineup）、あとから替えない。

- 本番の本（book.json の experiment が偽）は、いつも production（今の表）。手で book.json を
  書き換えても、弱いモデルに下げない（ADR 0003）
- 実験の本は、書く役（計画・執筆・仕上げ）だけを 1 つのモデルにそろえた組み合わせを選べる。
  検査役・採点役などの物差しは production のまま固定し、書く力の差だけを比べる
  （2026-12-14 の本人の選択。サブスクの長期トークンで動かす：ADR 0095）
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from evertome.generation.domain.book import BookMeta

OPUS = "claude-opus-5-5"
SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-5-5"
FABLE = "claude-fable-5-2"

PRODUCTION_TABLE: Mapping[str, str] = {
    "requirements": OPUS,  # 要件定義の支援（画面の対話）
    "chat": OPUS,  # 右のチャット欄（使い方の説明役と、修正の聞き取り役）
    "research": SONNET,  # 調査エージェント
    "planner": OPUS,  # 計画エージェント
    "plan_reviewer": OPUS,  # 計画レビュー
    "writer": OPUS,  # 執筆
    "content_reviewer": OPUS,  # 内容の検査
    "citation_reviewer": OPUS,  # 出典の検査（Sonnet を試す候補。docs/design/models.md）
    "consistency_reviewer": OPUS,  # 仕上げの一貫性レビュー（全章を通して読む、長い推論）
    "figure_reviewer": OPUS,  # 仕上げの図のレビュー
    "finisher": SONNET,  # 仕上げエージェント（指摘どおりに表記・言い回し・図を直す）
    "code_verifier": OPUS,  # コードの検証役（サンドボックスで動かす。#68）
    "revision_judge": OPUS,  # 修正項目の振り分け役（直す・重複・問題なしに分け、直し方を決める）
    "external_grader": OPUS,  # 評価の基盤の LLM の採点役（公開に出ている本をあとから採点。#346）
}

# 実験の組み合わせで替える「書く役」。修正の書き直しも writer の役で動く
WRITING_ROLES: tuple[str, ...] = ("planner", "writer", "finisher")

PRODUCTION_LINEUP = "production"


@dataclass(frozen=True)
class RoleModels:
    """役の名前 → モデルの ID。凍っているので、そのまま指紋（設定のバージョン）にできる。"""

    pairs: tuple[tuple[str, str], ...]
    overrides: tuple[tuple[str, "Resolved"], ...] = ()

    @classmethod
    def of(cls, table: Mapping[str, str]) -> "RoleModels":
        return cls(tuple(sorted(table.items())))

    def __getitem__(self, role: str) -> str:
        for name, model in self.pairs:
            if name == role:
                return model
        raise KeyError(role)

    def as_dict(self) -> dict[str, str]:
        return dict(self.pairs)


@dataclass(frozen=True)
class ModelLineup:
    """名前付きのモデルの組み合わせ。writing_model が空なら production の表そのまま。"""

    name: str
    description: str
    writing_model: str = ""

    def models(self) -> RoleModels:
        table = dict(PRODUCTION_TABLE)
        if self.writing_model:
            table.update(dict.fromkeys(WRITING_ROLES, self.writing_model))
        return RoleModels.of(table)


LINEUPS: Mapping[str, ModelLineup] = {
    lineup.name: lineup
    for lineup in (
        ModelLineup(PRODUCTION_LINEUP, "本番の表（本番の本はいつもこれ）"),
        ModelLineup("writers-opus", "書く役（計画・執筆・仕上げ）を全部 Opus", OPUS),
        ModelLineup("writers-sonnet", "書く役（計画・執筆・仕上げ）を全部 Sonnet", SONNET),
        ModelLineup("writers-haiku", "書く役（計画・執筆・仕上げ）を全部 Haiku", HAIKU),
        ModelLineup("writers-fable", "書く役（計画・執筆・仕上げ）を全部 Fable", FABLE),
    )
}

PRODUCTION = LINEUPS[PRODUCTION_LINEUP].models()


def check_lineup(name: str) -> ModelLineup:
    """組み合わせの名前を確かめる。知らない名前なら ValueError。"""
    lineup = LINEUPS.get(name)
    if lineup is None:
        raise ValueError(
            f"知らないモデルの組み合わせです：{name}（選べるもの：{', '.join(LINEUPS)}）"
        )
    return lineup


def resolve_models(meta: "BookMeta") -> RoleModels:
    """本の設定から、役ごとのモデルを決める（決定的・副作用なし）。"""
    if not meta.experiment:
        return PRODUCTION
    if meta.model_snapshot is not None:
        return meta.model_snapshot
    return check_lineup(meta.model_lineup).models()


@dataclass(frozen=True)
class Choice:
    provider: Literal["claude", "codex"]
    family: str
    policy: Literal["latest", "fixed"] = "latest"
    version: str | None = None
    effort: str | None = None


@dataclass(frozen=True)
class Candidate:
    provider: Literal["claude", "codex"]
    family: str
    model_id: str
    version: str | None = None
    latest: bool = False
    efforts: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()


@dataclass(frozen=True)
class Resolved:
    choice: Choice
    model_id: str
    version: str | None


def resolve_choice(choice: Choice, candidates: tuple[Candidate, ...]) -> Resolved:
    """提供元が明示した版と最新指定だけを信用する。順番・IDからは推測しない。"""
    matches = [
        c
        for c in candidates
        if c.provider == choice.provider
        and c.family == choice.family
        and c.model_id
        and (
            (choice.policy == "latest" and choice.version is None and c.latest)
            or (
                choice.policy == "fixed"
                and choice.version
                and (c.version or c.model_id) == choice.version
            )
        )
        and (choice.effort is None or choice.effort in c.efforts)
    ]
    if len(matches) != 1:
        raise ValueError("候補が一意に決まりません。提供元・種類・版・推論設定を確認してください")
    candidate = matches[0]
    return Resolved(choice, candidate.model_id, candidate.version)


def freeze_models(
    lineup: str, choices: Mapping[str, Choice], candidates: tuple[Candidate, ...]
) -> RoleModels:
    table = check_lineup(lineup).models().as_dict()
    overrides = []
    for role, choice in sorted(choices.items()):
        if role not in table:
            raise ValueError(f"{role}: 未知の役です")
        if choice.provider == "codex" and role not in ("writer", "content_reviewer"):
            raise ValueError(f"{role}: Codex は執筆・内容検査のみ対応しています")
        try:
            resolved = resolve_choice(choice, tuple(c for c in candidates if role in c.roles))
        except ValueError as exc:
            raise ValueError(f"{role}: {exc}") from exc
        table[role] = resolved.model_id
        overrides.append((role, resolved))
    return RoleModels(tuple(sorted(table.items())), tuple(overrides))
