import platform

from book_fixtures import REQUIREMENTS

from textbook_creator.adapters.notify import MacNotifier
from textbook_creator.adapters.storage.library import Library, folder_name
from textbook_creator.application.phases.requirements.spec import validate
from textbook_creator.entrypoints.bootstrap import book_app, make_runner, open_book


def test_requirements_validator():
    assert validate(REQUIREMENTS) == []
    problems = validate({**REQUIREMENTS, "in_scope": ["A", "B"], "out_of_scope": ["A"]})
    assert any("両方" in p for p in problems)
    assert any("3 つ以上" in p for p in problems)


def test_app_keeps_runs_inside_the_book(book):
    app = book_app(book)
    assert app.settings.runs_dir == book.resolve() / "runs"
    assert app.settings.stop_file == book.resolve() / "runs" / "STOP"


def test_mac_notification_title_stays_textbook_creator(book, monkeypatch):
    monkeypatch.setattr(platform, "system", lambda: "Darwin")
    runner = make_runner(book_app(book))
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
    open_book(book.root).intake.commit(REQUIREMENTS)
    assert library.get(book.id).name == REQUIREMENTS["title"]


def test_folder_name_keeps_japanese_and_drops_path_characters():
    assert folder_name(" AI/エージェント: 入門 ") == "AI_エージェント_入門"


def test_other_requirements_lists_the_latest_version_of_other_real_books(tmp_path):
    from textbook_creator.application.books import other_requirements

    library = Library(tmp_path)
    current = library.create("今の本")
    previous = library.create("前の資格本")
    library.create("要件書がまだの本")
    simulated = library.create("作り物の本", simulate=True)
    open_book(previous.root).intake.commit(REQUIREMENTS)
    open_book(previous.root).intake.commit({**REQUIREMENTS, "title": "前の資格本"})
    open_book(simulated.root).intake.commit(REQUIREMENTS)
    open_book(current.root).intake.commit(REQUIREMENTS)

    [found] = other_requirements(library, open_book, current)
    assert (found.book_name, found.number) == ("前の資格本", 2)
    assert found.path == previous.root / "requirements" / "versions" / "v002.json"
