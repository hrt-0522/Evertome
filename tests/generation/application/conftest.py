import dataclasses
from pathlib import Path

import pytest
from book_fixtures import REQUIREMENTS

from evertome.entrypoints.bootstrap import book_app, make_runner
from evertome.generation.adapters.storage.conversations import IntakeStore
from evertome.generation.application.phases.plan import simulated
from evertome.generation.domain.layout import BookPaths


@pytest.fixture
def book(tmp_path: Path) -> Path:
    root = tmp_path / "book"
    root.mkdir()
    IntakeStore(BookPaths(root).requirements_dir).commit(REQUIREMENTS)
    return root


def judging(responder):
    """動かし方の判定を書かない試しの計画レビューは、全部「動かさずに分かる」と判定したことにする。"""

    def respond(options, prompt, services):
        data = responder(options, prompt, services)
        if options.output_format["schema"]["title"] == "PlanReview":
            return {"motion_checks": simulated.motion_checks(prompt), **data}
        return data

    return respond


@pytest.fixture
def run_plan():
    """作り物のセッションで計画のグラフを最後まで動かす。responder を差し替えられる。"""

    async def run(root: Path, responder=None):
        app = book_app(root)
        if responder is not None:
            app = dataclasses.replace(app, simulation_responder=judging(responder))
        runner = make_runner(app, simulate=True, simulate_step=0)
        return await runner.start("plan", {})

    return run
