"""エンジン（graphloop）：グラフで定義したエージェントの作業を、止まらずに動かし、記録を残す。

ワークフローの形は決めない。ノード・エッジ・役を書いたグラフを渡すと、
順に動かす・試し直す・続きから再開する・利用枠が尽きたら待つ・トレースを残す。
技術書の作り方（book）も画面（server）も、ここに依存する。逆の依存はない。
"""

from textbook_creator.engine.agents import AgentNodeExecutor
from textbook_creator.engine.app import DomainApp
from textbook_creator.engine.model import (
    Edge,
    Graph,
    Node,
    NodeContext,
    NodeResult,
    Registry,
    Role,
)
from textbook_creator.engine.runtime import (
    RateLimited,
    Runner,
    RunnerSettings,
    RunReport,
    WaitPolicy,
)

__all__ = [
    "AgentNodeExecutor",
    "DomainApp",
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
