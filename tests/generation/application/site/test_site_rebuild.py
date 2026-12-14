"""ページと CSS を一緒に作り直す（#82）。ページだけ組み直すと、新しいクラスの見た目がない。"""

from dataclasses import replace
from pathlib import Path

from book_fixtures import REQUIREMENTS, write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.site.rebuild import rebuild_site
from evertome.generation.domain.layout import BookPaths

CODE = "<pre><code>print(1)\n</code></pre>"


class RecordingRenderer:
    """CSS を作った回数を数える書き出し。"""

    def __init__(self, problems: list[str] | None = None) -> None:
        self.stylesheets = 0
        self.problems = problems or []

    def build_stylesheet(self, paths: BookPaths) -> list[str]:
        self.stylesheets += 1
        return self.problems

    def render_figures(self, paths: BookPaths, sources: list[Path]) -> list[str]:
        return []


def book_root(tmp_path: Path, with_design: bool = True) -> Path:
    book = Library(tmp_path / "books").create("本", simulate=True)
    if with_design:
        open_book(book.root).intake.commit(REQUIREMENTS)
        paths = write_two_chapter_book(book.root)
        draft = paths.draft_path("ch01")
        draft.write_text(draft.read_text(encoding="utf-8") + CODE, encoding="utf-8")
    return book.root


def test_pages_and_stylesheet_are_rebuilt_together(tmp_path):
    renderer = RecordingRenderer()
    services = replace(open_book(book_root(tmp_path)), renderer=renderer)

    assert rebuild_site(services) == []
    assert renderer.stylesheets == 1
    page = services.paths.page_path("ch01").read_text(encoding="utf-8")
    assert 'class="code-copy"' in page


def test_stylesheet_problems_are_returned(tmp_path):
    renderer = RecordingRenderer(["CSS を作れなかった：x"])
    services = replace(open_book(book_root(tmp_path)), renderer=renderer)
    assert rebuild_site(services) == ["CSS を作れなかった：x"]


def test_nothing_is_built_before_the_design_exists(tmp_path):
    renderer = RecordingRenderer()
    services = replace(open_book(book_root(tmp_path, with_design=False)), renderer=renderer)
    assert rebuild_site(services) == []
    assert renderer.stylesheets == 0
    assert not services.paths.page_path("ch01").exists()
