"""adapters の実装が、domain/ports.py の約束を満たすか。

Protocol は runtime_checkable なので isinstance で確かめられる。ただし見るのはメソッドと属性の
名前までで、引数と戻り値の型は見ない（型検査の道具は入れていない）。
"""

import pytest

from textbook_creator.adapters.claude.dialog import ClaudeDialog
from textbook_creator.adapters.fake.rendering import SimulatedRenderer
from textbook_creator.adapters.process.launcher import ProcessLauncher
from textbook_creator.adapters.publish.git_publisher import GitSitePublisher
from textbook_creator.adapters.rendering.browser import BrowserRenderer
from textbook_creator.adapters.storage.book_files import BookFileStore
from textbook_creator.adapters.storage.conversations import ChatStore, IntakeStore
from textbook_creator.adapters.storage.finish import FinishFile
from textbook_creator.adapters.storage.ledger import LedgerFile
from textbook_creator.adapters.storage.library import Library
from textbook_creator.adapters.storage.plan import PlanStore
from textbook_creator.adapters.storage.progress import (
    ChapterRounds,
    FinishSnapshot,
    ProgressStore,
    RevisionRounds,
)
from textbook_creator.adapters.storage.revisions import RevisionFile
from textbook_creator.adapters.versioning.git_versioning import GitBookVersioning
from textbook_creator.domain.layout import BookPaths
from textbook_creator.domain.ports import (
    AgentDialog,
    BookCatalog,
    BookFiles,
    BookVersioning,
    ChapterRoundsRepository,
    ChatRepository,
    FinishRepository,
    IntakeRepository,
    LedgerRepository,
    LinkVisitRepository,
    LoopLauncher,
    PlanRepository,
    ProgressRepository,
    Renderer,
    RevisionRepository,
    RoundsRepository,
    SitePublisher,
)
from textbook_creator.entrypoints.bootstrap import BookRenderer, make_supervisor, open_book


@pytest.fixture
def paths(tmp_path) -> BookPaths:
    return BookPaths(tmp_path)


def test_rounds_stores_do_not_carry_the_progress(paths):
    # 写しと差分を使う修正・仕上げに、進み具合の読み書きを持たせない（#137）
    for rounds in (ChapterRounds(paths), FinishSnapshot(paths), RevisionRounds(paths, ["ch01"])):
        assert not isinstance(rounds, ProgressRepository)
    assert not isinstance(ProgressStore(paths), RoundsRepository)


def test_storage_adapters_keep_the_ports(paths):
    pairs = [
        (PlanStore(paths), PlanRepository),
        (BookFileStore(paths), BookFiles),
        (ProgressStore(paths), ProgressRepository),
        (ChapterRounds(paths), ChapterRoundsRepository),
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
    assert isinstance(services.link_visits, LinkVisitRepository)


def test_book_renderer_follows_the_simulate_flag_at_each_call(paths):
    renderer = BookRenderer(paths)
    assert isinstance(renderer.chosen(), BrowserRenderer)
    paths.meta_path.write_text('{"simulate": true}', encoding="utf-8")
    assert isinstance(renderer.chosen(), SimulatedRenderer)


def test_library_and_process_launcher_keep_the_ports(tmp_path):
    assert isinstance(Library(tmp_path), BookCatalog)
    assert isinstance(ProcessLauncher(), LoopLauncher)


def test_make_supervisor_assembles_the_catalog_and_the_launcher(tmp_path):
    library = Library(tmp_path)
    supervisor = make_supervisor(library)
    assert supervisor.catalog is library
    assert isinstance(supervisor.launcher, ProcessLauncher)
    assert supervisor.open_book is open_book


def test_git_site_publisher_satisfies_the_site_publisher_port(tmp_path):
    assert isinstance(GitSitePublisher(tmp_path / ".publish"), SitePublisher)
    assert isinstance(GitBookVersioning(BookPaths(tmp_path)), BookVersioning)
