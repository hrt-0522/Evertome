"""adapters の実装が、domain/ports.py の約束を満たすか。

Protocol は runtime_checkable なので isinstance で確かめられる。ただし見るのはメソッドと属性の
名前までで、引数と戻り値の型は見ない（型検査の道具は入れていない）。
"""

import pytest

from textbook_creator.adapters.claude.dialog import ClaudeDialog
from textbook_creator.adapters.fake.rendering import SimulatedRenderer
from textbook_creator.adapters.rendering.browser import BrowserRenderer
from textbook_creator.adapters.storage.conversations import ChatStore, IntakeStore
from textbook_creator.adapters.storage.finish import FinishFile
from textbook_creator.adapters.storage.ledger import LedgerFile
from textbook_creator.adapters.storage.plan import PlanStore
from textbook_creator.adapters.storage.progress import FinishSnapshot, RevisionRounds, WriteStore
from textbook_creator.adapters.storage.revisions import RevisionFile
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import (
    AgentDialog,
    ChatRepository,
    FinishRepository,
    IntakeRepository,
    LedgerRepository,
    PlanRepository,
    ProgressRepository,
    Renderer,
    RevisionRepository,
    RoundsRepository,
)
from textbook_creator.entrypoints.bootstrap import BookRenderer, open_book


@pytest.fixture
def paths(tmp_path) -> BookPaths:
    return BookPaths(tmp_path)


def test_storage_adapters_keep_the_ports(paths):
    pairs = [
        (PlanStore(paths), PlanRepository),
        (WriteStore(paths), ProgressRepository),
        (FinishSnapshot(paths), RoundsRepository),
        (RevisionRounds(paths, ["ch01"]), RoundsRepository),
        (LedgerFile(paths), LedgerRepository),
        (RevisionFile(paths), RevisionRepository),
        (FinishFile(paths), FinishRepository),
        (IntakeStore(paths.requirements_dir), IntakeRepository),
        (ChatStore(paths), ChatRepository),
    ]
    for adapter, port in pairs:
        assert isinstance(adapter, port), (
            f"{type(adapter).__name__} が {port.__name__} を満たさない"
        )


def test_claude_dialog_keeps_the_port():
    assert isinstance(ClaudeDialog(), AgentDialog)


def test_renderers_keep_the_port(paths):
    for renderer in (BrowserRenderer(), SimulatedRenderer(), BookRenderer(paths)):
        assert isinstance(renderer, Renderer)


def test_open_book_assembles_every_port(tmp_path):
    services = open_book(tmp_path)
    assert isinstance(services.plan, PlanRepository)
    assert isinstance(services.progress, ProgressRepository)
    assert isinstance(services.intake, IntakeRepository)
    assert isinstance(services.chat, ChatRepository)
    assert isinstance(services.ledger.repository, LedgerRepository)
    assert isinstance(services.revisions.repository, RevisionRepository)
    assert isinstance(services.finish.repository, FinishRepository)
    assert isinstance(services.renderer, Renderer)
    assert isinstance(services.finish_snapshot, RoundsRepository)
    assert isinstance(services.revision_rounds(["ch01"]), RoundsRepository)
    assert isinstance(services.dialog, AgentDialog)


def test_book_renderer_follows_the_simulate_flag_at_each_call(paths):
    renderer = BookRenderer(paths)
    assert isinstance(renderer.chosen(), BrowserRenderer)
    paths.meta_path.write_text('{"simulate": true}', encoding="utf-8")
    assert isinstance(renderer.chosen(), SimulatedRenderer)
