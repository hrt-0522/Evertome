import platform

from book_fixtures import REQUIREMENTS

from textbook_creator.adapters.notify import MacNotifier
from textbook_creator.adapters.storage.library import Library, folder_name
from textbook_creator.application.app import make_app
from textbook_creator.application.phases.requirements.spec import validate
from textbook_creator.entrypoints.bootstrap import make_runner


def test_requirements_validator():
    assert validate(REQUIREMENTS) == []
    problems = validate({**REQUIREMENTS, "in_scope": ["A", "B"], "out_of_scope": ["A"]})
    assert any("両方" in p for p in problems)
    assert any("3 つ以上" in p for p in problems)


def test_app_keeps_runs_inside_the_book(book):
    app = make_app(book)
    assert app.settings.runs_dir == book.resolve() / "runs"
    assert app.settings.stop_file == book.resolve() / "runs" / "STOP"


def test_mac_notification_title_stays_textbook_creator(book, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    runner = make_runner(make_app(book))
    titles = [n.title for n in runner.notifier.notifiers if isinstance(n, MacNotifier)]
    assert titles == ["Textbook Creator"]


def test_library_lists_folders_with_book_json(tmp_path):
    library = Library(tmp_path)
    (tmp_path / "not-a-book").mkdir()
    created = library.create("AI エージェント 入門", simulate=True)

    assert created.id == "AI_エージェント_入門"
    assert [b.id for b in library.books()] == ["AI_エージェント_入門"]
    assert library.get("AI_エージェント_入門").simulate is True
    assert library.get("../etc") is None


def test_library_names_the_book_after_the_committed_title(tmp_path):
    library = Library(tmp_path)
    book = library.create("仮の題")
    book.intake_store().commit(REQUIREMENTS)
    assert library.get(book.id).name == REQUIREMENTS["title"]


def test_folder_name_keeps_japanese_and_drops_path_characters():
    assert folder_name(" AI/エージェント: 入門 ") == "AI_エージェント_入門"
