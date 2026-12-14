"""本 1 冊のトレースの画面（#349）：仕事の単位を絞り込み、試行 1 つのスパンと関門の判定を見る。"""

import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
from support import FakeAgent, book_registry

from evertome.entrypoints.bootstrap import open_book
from evertome.workflow.runtime import Runner, RunnerSettings

from .conftest import needs_chromium
from .test_screen_narrow_and_axe import axe_violations

pytestmark = needs_chromium

ERROR = {"location": "1.1", "problem": "数が違う", "reason": "資料では 3", "fix": "3 にする"}


def trace_a_book(library, registry, book_id="trace-book", name="トレースの本") -> str:
    book = library.create(name, simulate=True, book_id=book_id)
    registry.gate_script.extend(["failed", "passed"])  # ch01 は周 1 で不合格、周 2 で合格
    agent = FakeAgent({"writer": ["done", "done", "done"]})
    settings = RunnerSettings(
        runs_dir=book.paths.runs_dir, trace_context_keys=("chapter_id", "attempt", "round")
    )
    runner = Runner(registry, book.root, settings, agent_executor=agent)
    with ThreadPoolExecutor(1) as pool:
        pool.submit(asyncio.run, runner.start("book", {"attempt": 1})).result()
    services = open_book(book.root)
    services.chapter_rounds.save_round_file(
        "ch01", 1, 1, "content", {"passed": False, "errors": [ERROR]}
    )
    services.chapter_rounds.save_round_file("ch01", 1, 2, "content", {"passed": True})
    return book.id


@pytest.fixture
def traced_book(library, registry):
    return trace_a_book(library, registry)


def test_find_an_attempt_and_read_why_it_failed(page, server, traced_book):
    page.goto(f"{server.url}/books")
    # トレースは観測の基盤の中（#511）：左の案内の Observability → 開いた基盤の中の Traces
    navigation = page.get_by_role("navigation", name="案内")
    navigation.get_by_role("link", name="Observability").click()
    page.wait_for_url("**/observability")
    navigation.get_by_role("link", name="Traces", exact=True).click()
    page.wait_for_url("**/traces")
    page.get_by_role("table", name="トレースの一覧").get_by_role(
        "link", name="ch01 の試行 1"
    ).wait_for()
    page.get_by_label("本", exact=True).select_option(traced_book)
    page.wait_for_url(f"**/traces?book={traced_book}")

    table = page.get_by_role("table", name="トレースの一覧")
    table.get_by_role("link", name="ch01 の試行 1").wait_for()
    assert table.get_by_role("row").count() == 3  # 見出し＋2 試行

    page.get_by_label("結果").select_option("failed")
    page.get_by_text("当てはまる試行はありません").wait_for()
    page.get_by_label("結果").select_option("")
    page.get_by_label("章", exact=True).fill("ch01")
    page.wait_for_url("**chapter=ch01**")
    table.get_by_role("link", name="ch02 の試行 1").wait_for(state="detached")

    table.get_by_role("link", name="ch01 の試行 1").click()
    page.wait_for_url(f"**/traces/*?book={traced_book}")
    page.get_by_role("heading", name="ch01 の試行 1").wait_for()
    crumbs = page.get_by_role("navigation", name="パンくず")
    assert "Traces" in crumbs.inner_text()

    spans = page.get_by_role("list", name="スパン")
    spans.get_by_text("関門：不合格（指摘 1）").wait_for()
    spans.get_by_text("関門：合格").wait_for()
    rounds = page.get_by_role("region", name="周ごとの判定")
    rounds.get_by_role("region", name="試行 1・周 1").get_by_text("内容の検査：不合格").wait_for()
    rounds.get_by_text("数が違う").wait_for()
    assert axe_violations(page) == []

    spans.get_by_role("button", name="invoke_agent writer").first.click()
    page.get_by_role("link", name="この実行のトレースで開く").wait_for()


def test_chapter_page_links_to_its_traces(page, server, traced_book, library):
    from evertome.generation.adapters.storage.progress import ProgressStore
    from evertome.generation.domain.book import ChapterProgress, Progress

    book = library.get(traced_book)
    ProgressStore(book.paths).save_progress(
        Progress(
            design_version="v001",
            chapters=[
                ChapterProgress(
                    id="ch01", title="はじめに", part_id="p1", plan_digest="", status="passed"
                )
            ],
        )
    )
    page.goto(f"{server.url}/books/{traced_book}/chapters/ch01/rounds")
    page.get_by_role("link", name="この章のトレース").click()
    page.wait_for_url(f"**/traces?book={traced_book}&chapter=ch01")
    page.get_by_role("table", name="トレースの一覧").get_by_role(
        "link", name="ch01 の試行 1"
    ).wait_for()


def test_list_attempts_across_books(page, server, library, registry):
    """本を選ばなければ、全部の本の試行を新しい順に、本の列を付けて並べる（#380）。"""
    trace_a_book(library, registry, "first-book", "一冊め")
    trace_a_book(library, book_registry(), "second-book", "二冊め")
    page.goto(f"{server.url}/traces")
    table = page.get_by_role("table", name="トレースの一覧")
    table.get_by_role("link", name="二冊め").first.wait_for()
    assert table.get_by_role("row").count() == 5  # 見出し＋2 冊×2 試行
    assert table.get_by_role("link", name="一冊め").count() == 2
    assert axe_violations(page) == []

    page.get_by_label("章", exact=True).fill("ch01")
    page.wait_for_url("**/traces?chapter=ch01")
    table.get_by_role("link", name="ch02 の試行 1").first.wait_for(state="detached")
    table.get_by_role("row", name="一冊め").get_by_role("link", name="ch01 の試行 1").click()
    page.wait_for_url("**/traces/*?book=first-book")
    page.get_by_role("heading", name="ch01 の試行 1").wait_for()
