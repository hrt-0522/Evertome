"""ワークフロー（旧 engine・graphloop）：グラフで定義したエージェントの作業を、
止まらずに動かし、記録を残す。

ワークフローの形は決めない。ノード・エッジ・役を書いたグラフを渡すと、
順に動かす・試し直す・続きから再開する・利用枠が尽きたら待つ・トレースを残す。
本のことも Claude のことも知らない。エージェントを動かす口（AgentExecutor）と通知（Notifier）は
外から渡してもらう（実装は adapters/、組み立ては entrypoints/bootstrap.py）。
使う側がここに依存する。逆の依存はない。
"""

from textbook_creator.workflow.model import (
    Edge,
    Graph,
    Node,
    NodeContext,
    NodeResult,
    Registry,
    Role,
)
from textbook_creator.workflow.runtime import (
    RateLimited,
    Runner,
    RunnerSettings,
    RunReport,
    WaitPolicy,
)

__all__ = [
    "Edge",
    "Graph",
    "Node",
    "NodeContext",
    "NodeResult",
    "RateLimited",
    "Registry",
    "Role",
    "RunReport",
    "Runner",
    "RunnerSettings",
    "WaitPolicy",
]
