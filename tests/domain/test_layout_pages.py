"""ページの置き場所（domain/layout.py）。表紙の本文（index）の図とページ（#80）。"""

from textbook_creator.adapters.storage.book_files import BookFileStore
from textbook_creator.domain.layout import COVER_ID, BookPaths, figure_number


def test_figure_numbers_of_pages():
    assert figure_number("ch07") == "07"
    assert figure_number(COVER_ID) == "00"


def test_the_cover_figures_and_page(tmp_path):
    paths = BookPaths(tmp_path)
    paths.figures_dir.mkdir()
    for name in ("fig-00-01_map.html", "fig-01-01_x.html"):
        (paths.figures_dir / name).write_text("", encoding="utf-8")
    assert [path.name for path in BookFileStore(paths).figure_sources(COVER_ID)] == [
        "fig-00-01_map.html"
    ]
    assert paths.built_page_path(COVER_ID) == paths.build_dir / "index.html"
    assert paths.built_page_path("ch01") == paths.page_path("ch01")


def test_book_paths_only_decide_places():
    """BookPaths は場所を決めるだけで、フォルダを読まない（#241）。"""
    import inspect

    from textbook_creator.domain import layout

    source = inspect.getsource(layout)
    for reading in (
        ".glob(",
        ".rglob(",
        ".iterdir(",
        ".stat(",
        ".exists(",
        ".is_file(",
        ".is_dir(",
    ):
        assert reading not in source, reading
