"""変更の記録の画面（#239）：記録を選び、本文を直した章を開いて差分を見る。"""

import json
import re

from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning
from evertome.generation.domain.layout import BookPaths

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_pick_a_record_and_read_the_chapter_diff(page, server, library):
    book = library.create("一冊め", book_id="first-book")
    chapters = [{"id": "ch01", "title": "はじめに"}]
    design = {"outline": {"parts": [{"id": "p1", "chapters": chapters}]}}
    write(book.root, "design/v001.json", json.dumps(design))
    write(book.root, "manuscript/ch01/draft.html", "<h1>はじめに</h1><p>古い段落</p>")
    versioning = GitBookVersioning(BookPaths(book.root))
    assert versioning.record("1 章を書く", push=False) is not None
    write(book.root, "manuscript/ch01/draft.html", "<h1>はじめに</h1><p>新しい段落</p>")
    second = versioning.record("ch01 を直す", push=False)
    assert second is not None

    page.goto(f"{server.url}/books/first-book")
    page.get_by_role("navigation", name="案内").get_by_role("link", name="Changelog").click()
    page.wait_for_url("**/books/first-book/changes")
    page.get_by_role("heading", name="Changelog").wait_for()

    records = page.get_by_role("navigation", name="記録の一覧")
    records.get_by_role("link", name=re.compile("ch01 を直す")).click()
    page.wait_for_url(f"**/books/first-book/changes?version={second.commit}")
    changed = page.get_by_role("region", name="この記録で変わったもの")
    changed.get_by_role("heading", name="ch01 を直す").wait_for()
    changed.get_by_text("ch01 はじめに").click()
    diff = changed.get_by_role("list", name="ch01 はじめに の差分")
    diff.get_by_text("新しい段落").wait_for()
    assert diff.get_by_text("古い段落").count() == 1
    assert axe_violations(page) == []
