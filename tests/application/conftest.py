import dataclasses
from pathlib import Path

import pytest
from book_fixtures import REQUIREMENTS

from textbook_creator.adapters.storage.conversations import IntakeStore
from textbook_creator.application.app import make_app
from textbook_creator.domain.layout import BookPaths
from textbook_creator.entrypoints.bootstrap import make_runner


@pytest.fixture
def book(tmp_path: Path) -> Path:
    root = tmp_path / "book"
    root.mkdir()
    IntakeStore(BookPaths(root).requirements_dir).commit(REQUIREMENTS)
    return root


@pytest.fixture
def run_plan():
    """作り物のセッションで計画のグラフを最後まで動かす。responder を差し替えられる。"""

    async def run(root: Path, responder=None):
        app = make_app(root)
        if responder is not None:
            app = dataclasses.replace(app, simulation_responder=responder)
        runner = make_runner(app, simulate=True, simulate_step=0)
        return await runner.start("plan", {})

    return run
