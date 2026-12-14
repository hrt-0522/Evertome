"""ノードの実行に渡すものと、ノードが返すもの。"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from evertome.workflow.model.graph import Context

if TYPE_CHECKING:
    from evertome.workflow.tracing.tracer import Span


@dataclass
class NodeResult:
    outcome: str  # 結果の札。ノードが宣言した札のどれか
    updates: Context = field(default_factory=dict)  # 文脈に反映する値
    attributes: dict[str, Any] = field(default_factory=dict)  # スパンに足す属性
    note: str = ""  # 人が読む短い説明（ダッシュボードの「最近の出来事」に出す）
    # 説明の言い方の code と差し込む値（画面が言い直す。workflow は中身を知らない。#470）
    note_code: str = ""
    note_values: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class NodeContext:
    """ノードに渡す情報。文脈は写しなので、ノードが書き換えても実行器には響かない。"""

    run_id: str
    graph_name: str
    node_id: str
    context: Context
    project_root: Path
    run_dir: Path
    span: "Span"
    # 外から差し込んだもの（保存の置き場など）。workflow は中身を知らず、そのまま渡すだけ。
    # 何を入れるかは、ループを組み立てる側（entrypoints/bootstrap.py）が決める
    services: Any = None
    # 実行の頭のスパンに付けた属性（RunnerSettings.run_attributes の写し）。中身はエンジンは知らない
    run_attributes: dict[str, Any] = field(default_factory=dict)

    def session_log_path(self, label: str) -> Path:
        """エージェントの生ログの置き場所。"""
        return self.run_dir / "sessions" / f"{label}.jsonl"


def as_node_result(value: "NodeResult | str") -> NodeResult:
    """関数ノードは札の文字列だけを返してもよい。"""
    return value if isinstance(value, NodeResult) else NodeResult(outcome=value)
