"""狭い画面（スマホ）で案内をたたみ、主な画面が axe の検査を通る（#370、ADR 0048・0051）。"""

from pathlib import Path

import axe_playwright_python
import pytest
from book_fixtures import write_two_chapter_book

from textbook_creator.common.files import write_json_atomic

from .conftest import needs_chromium

pytestmark = needs_chromium

# axe-core の本体は、Python の開発用の依存 axe-playwright-python に入っているものを使う
# （画面の CI ではない Python のジョブには web/node_modules がないため）
AXE = Path(axe_playwright_python.__file__).parent / "axe.min.js"
PHONE = {"width": 375, "height": 812}
DESKTOP = {"width": 1440, "height": 900}

# 主な画面（本の外と、本の中のページ）
PAGES = [
    "",
    "requirements",
    "documents",
    "chapters",
    "chapters/ch01/rounds",
    "runs",
    "outputs",
    "releases",
    "settings",
    "finish",
    "revisions",
    "ledger",
    "links",
]


def finished_book(library):
    book = library.create("確かめる本", simulate=True)
    write_two_chapter_book(book.root)
    write_json_atomic(book.paths.finish_state_path, {"status": "completed"})
    return book


def axe_violations(page) -> list[str]:
    """開いているページを axe で確かめ、違反を「規則：どこ」の一覧で返す。"""
    page.add_script_tag(path=str(AXE))
    result = page.evaluate(
        "async () => { const contrast = (n) => { const d = n.any[0]?.data;"
        " return d && d.fgColor ? `（${d.fgColor} / ${d.bgColor} = ${d.contrastRatio}）` : ''; };"
        " return (await axe.run(document, { resultTypes: ['violations'] })).violations"
        ".flatMap((v) => v.nodes.map((n) => v.id + '：' + n.target.join(' ') + contrast(n))); }"
    )
    return result


def no_horizontal_scroll(page) -> bool:
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


def test_phone_folds_the_navigation_into_a_drawer(page, server, library):
    book = finished_book(library)
    page.set_viewport_size(PHONE)
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("navigation", name="パンくず").wait_for()
    assert not page.get_by_role("navigation", name="案内").is_visible()  # 左の案内は画面を占めない
    assert no_horizontal_scroll(page)

    page.get_by_role("button", name="メニューを開く").click()
    drawer = page.get_by_role("dialog", name="Menu")
    drawer.wait_for()
    drawer.get_by_role("link", name="Revisions").click()
    page.wait_for_url(f"**/books/{book.id}/revisions")
    drawer.wait_for(state="detached")  # 選ぶと引き出しは閉じる
    assert no_horizontal_scroll(page)


def test_desktop_keeps_the_side_navigation(page, server, library):
    book = finished_book(library)
    page.set_viewport_size(DESKTOP)
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("navigation", name="案内").wait_for()
    assert page.get_by_role("button", name="メニューを開く").count() == 0


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_main_pages_pass_axe(page, server, library, viewport):
    book = finished_book(library)
    page.set_viewport_size(viewport)
    found: dict[str, list[str]] = {}
    book_pages = [f"/books/{book.id}/{name}".rstrip("/") for name in PAGES]
    global_pages = ["/books", "/settings", "/status", "/traces", f"/traces?book={book.id}"]
    for path in [*global_pages, *book_pages]:
        page.goto(server.url + path)
        page.get_by_role("main").wait_for()
        page.wait_for_load_state("networkidle")
        violations = axe_violations(page)
        if violations:
            found[path] = violations
        if viewport is PHONE:
            assert no_horizontal_scroll(page), path
    assert found == {}
