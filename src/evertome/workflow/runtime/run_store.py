"""実行ごとのファイル（run.json、graph.json、checkpoint.json、domain.json）。

実行器は書くだけ、ダッシュボードは読むだけ。両者のつながりはこのファイルだけにする。
"""

import secrets
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from evertome.common.files import now_iso, read_json, write_json_atomic
from evertome.workflow.model import Context

RunStatus = Literal["running", "waiting", "completed", "stopped", "paused", "failed"]

RUN_FILE = "run.json"
GRAPH_FILE = "graph.json"
CHECKPOINT_FILE = "checkpoint.json"
DOMAIN_FILE = "domain.json"


@dataclass
class Frame:
    """グラフの入れ子 1 段。子グラフに入るたびに 1 段積む。"""

    graph: str
    node: str
    context: Context
    # 仕事の単位のグラフ（own_trace）の段だけ：その段のトレース ID。再開しても同じトレースに続ける
    trace_id: str | None = None


@dataclass
class Checkpoint:
    frames: list[Frame]
    step: int = 0
    edge_counts: dict[str, int] = field(default_factory=dict)
    # 実行中のノード（ダッシュボードの「いまここ」）。ノードの切れ目では None
    current: dict[str, Any] | None = None

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "Checkpoint":
        return cls(
            frames=[Frame(**frame) for frame in data["frames"]],
            step=data.get("step", 0),
            edge_counts=data.get("edge_counts", {}),
            current=data.get("current"),
        )


@dataclass
class RunRecord:
    run_id: str
    graph: str
    graph_version: str
    status: RunStatus
    started_at: str
    updated_at: str
    ended_at: str | None = None
    outcome: str | None = None  # 入口のグラフが終わったノードの名前
    error: str | None = None
    wait_until: str | None = None
    wait_reason: str | None = None  # 日本語の文
    wait_code: str | None = None  # 画面が言い直すための code と値（#466）
    wait_values: dict[str, str] = field(default_factory=dict)
    resumed_at: list[str] = field(default_factory=list)


# あとから足した、空の既定値を持つ項目。古い run.json では欠けるか null（#481・#498）
RECORD_DEFAULTS: dict[str, Callable[[], Any]] = {"wait_values": dict, "resumed_at": list}


def read_run_record(path: Path) -> dict[str, Any] | None:
    """run.json を読み、欠けた項目と null の項目を既定値にそろえる。ファイルがなければ None。

    読む側（実行器・ダッシュボード・見回り）はみなここを通るので、入口ごとに補わなくてよい。
    """
    data = read_json(path)
    if data is None:
        return None
    filled = {key: make() for key, make in RECORD_DEFAULTS.items() if data.get(key) is None}
    return {**data, **filled}


class RunStore:
    def __init__(self, runs_dir: Path) -> None:
        self.runs_dir = runs_dir

    def new_run_id(self, graph_name: str) -> str:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return f"{stamp}-{graph_name}-{secrets.token_hex(2)}"

    def run_dir(self, run_id: str) -> Path:
        return self.runs_dir / run_id

    def save_run(self, record: RunRecord) -> None:
        record.updated_at = now_iso()
        write_json_atomic(self.run_dir(record.run_id) / RUN_FILE, asdict(record))

    def load_run(self, run_id: str) -> RunRecord:
        data = read_run_record(self.run_dir(run_id) / RUN_FILE)
        if data is None:
            raise FileNotFoundError(f"実行 {run_id} がありません（{self.runs_dir}）")
        return RunRecord(**data)

    def save_checkpoint(self, run_id: str, checkpoint: Checkpoint) -> None:
        write_json_atomic(self.run_dir(run_id) / CHECKPOINT_FILE, checkpoint.to_json())

    def load_checkpoint(self, run_id: str) -> Checkpoint:
        data = read_json(self.run_dir(run_id) / CHECKPOINT_FILE)
        if data is None:
            raise FileNotFoundError(f"実行 {run_id} のチェックポイントがありません")
        return Checkpoint.from_json(data)

    def save_graph(self, run_id: str, description: dict[str, Any]) -> None:
        write_json_atomic(self.run_dir(run_id) / GRAPH_FILE, description)

    def save_domain(self, run_id: str, table: dict[str, Any]) -> None:
        write_json_atomic(self.run_dir(run_id) / DOMAIN_FILE, table)
