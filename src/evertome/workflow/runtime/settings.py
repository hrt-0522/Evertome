"""実行器の設定。"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from evertome.workflow.runtime.limits import WaitPolicy


@dataclass(frozen=True)
class RunnerSettings:
    runs_dir: Path  # 実行ごとのフォルダを置く場所
    stop_file: Path | None = None  # これがあれば、ノードの切れ目で止める
    max_steps: int = 10_000  # 定義の誤りで無限に回るのを防ぐ上限
    wait: WaitPolicy = field(default_factory=WaitPolicy)
    # ノードのスパンに属性として残す文脈のキー（例：round）
    trace_context_keys: tuple[str, ...] = ()
    # この札で終わったノードは、スパンを error にする
    error_outcomes: tuple[str, ...] = ("error", "violated")
    # macOS の通知の見出し。None なら DomainApp の name を使う（make_runner が埋める）
    notification_title: str | None = None
    # 実行の頭のスパンに付け、ノードにも渡す属性（組み立てる側が決める。エンジンは中身を知らない。
    # 例：設定のバージョン。#512）
    run_attributes: Mapping[str, Any] = field(default_factory=dict)
    # 外部権限の上限を開始時に保存し、再開前に復元する。
    prepare_run: Callable[[Path, bool], None] | None = None
    before_node: Callable[[], None] | None = None
