"""基盤のトップ（#514）：4 つの基盤ごとに、本をまたいだ数字と欄を出す。"""

import pytest

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium

# 基盤ごとに、数字の欄に必ず出る名前と、欄の見出し
EXPECTED = {
    "generation": (["動いているループ", "脇に置いた章", "今日の実行"], ["動いている本"]),
    "evaluation": (["採点した本", "平均点（いちばん新しい採点）"], ["本ごとの採点の推移"]),
    "observability": (
        ["トレース（24 時間）", "不合格・失敗", "仕事 1 つの時間（中央値）", "費用（今日）"],
        ["役ごとの仕事の数（24 時間）", "失敗と待ち", "最近のトレース"],
    ),
    "delivery": (["公開中の本", "出し直せる本", "控えが遅れている本"], ["本ごとの配布"]),
}


@pytest.mark.parametrize("platform", sorted(EXPECTED))
def test_each_platform_page_summarizes_every_book(page, server, library, platform):
    library.create("一冊め", simulate=True, book_id="first-book")
    page.goto(f"{server.url}/{platform}")
    kpis = page.get_by_role("region", name="この基盤の数字")
    labels, panels = EXPECTED[platform]
    for label in labels:
        kpis.get_by_text(label, exact=True).wait_for()
    for panel in panels:
        page.get_by_role("region", name=panel).wait_for()
    assert axe_violations(page) == []


def test_delivery_lists_each_book_with_its_backup(page, server, library):
    library.create("一冊め", simulate=True, book_id="first-book")
    page.goto(f"{server.url}/delivery")
    table = page.get_by_role("region", name="本ごとの配布")
    table.get_by_role("link", name="一冊め").click()
    page.wait_for_url("**/books/first-book/releases")
