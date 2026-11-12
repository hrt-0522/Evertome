"""部品の組み立て。外部とつながる実装（adapters）を、内側の約束に差し込むのはここだけにする。

- エージェントを動かす口：本物は Claude Agent SDK、作り物で動かすときは adapters/fake のセッション
- 通知：ファイルに残す通知に、macOS なら通知センターを足す
"""

from dataclasses import replace

from textbook_creator.adapters.claude import AgentNodeExecutor
from textbook_creator.adapters.fake.session import SimulatedSession
from textbook_creator.adapters.notify import default_notifier
from textbook_creator.application.loops import DomainApp
from textbook_creator.workflow.runtime import Runner


def make_runner(app: DomainApp, simulate: bool = False, simulate_step: float = 0.4) -> Runner:
    registry = app.build_registry()
    settings = app.settings
    if settings.notification_title is None:
        settings = replace(settings, notification_title=app.name)
    if simulate:
        session = SimulatedSession(app.simulation_responder, simulate_step)
        executor = AgentNodeExecutor(app.project_root, session_runner=session)
    else:
        executor = AgentNodeExecutor(app.project_root)
    notifier = default_notifier(settings.runs_dir, settings.notification_title or app.name)
    return Runner(registry, app.project_root, settings, agent_executor=executor, notifier=notifier)
