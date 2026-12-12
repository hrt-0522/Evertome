"""実行の画面（一覧・概要・トレース・集計）が、型を付けた API（#146）の答えで描けるか。"""

import asyncio
import re
from concurrent.futures import ThreadPoolExecutor

import pytest
from support import FakeAgent

from textbook_creator.workflow.model import NodeResult
from textbook_creator.workflow.runtime import Runner, RunnerSettings

from .conftest import needs_chromium

pytestmark = needs_chromium


@pytest.fixture
def finished_run(library, registry):
    """終わった実行を 1 つ置く（Chromium を動かす側とぶつからないよう、別のスレッドで動かす）。"""
    book = library.create("実行を見る本", simulate=True)
    agent = FakeAgent(
        {"writer": [NodeResult("done", attributes={"gen_ai.usage.input_tokens": 1500})] * 2}
    )
    settings = RunnerSettings(runs_dir=book.root / "runs", trace_context_keys=("chapter_id",))
    runner = Runner(registry, book.root, settings, agent_executor=agent)
    with ThreadPoolExecutor(1) as pool:
        report = pool.submit(asyncio.run, runner.start("book")).result()
    return book.id, report.run_id


def test_runs_pages_draw_from_the_typed_api(page, server, finished_run):
    book_id, run_id = finished_run
    base = f"{server.url}/books/{book_id}"

    page.goto(f"{base}/runs")
    row = page.locator("tr", has_text=run_id)
    row.wait_for()
    assert "3.0K" in row.inner_text()  # 入力と出力のトークン（input_tokens と output_tokens）
    row.get_by_role("link").click()  # 実行の名前はリンク（キーボードでも開ける。#371）
    page.wait_for_url(f"**/runs/{run_id}/overview")

    page.goto(f"{base}/runs/{run_id}/overview")
    page.get_by_text("入力", exact=True).first.wait_for()
    page.get_by_text("3.0K").first.wait_for()

    page.goto(f"{base}/runs/{run_id}/trace")
    page.get_by_text(re.compile(r"トレース（[1-9]\d* 本）")).wait_for()  # スパン（SpanPage）
    # stream に cursor を渡してつながる。ページを開き直すたびに出ること（描いてから受け取りを
    # 登録するまでにつながると、「接続していない」のままになっていた。#353）
    for _ in range(5):
        page.reload()
        page.get_by_text("ライブ接続中").wait_for(timeout=5000)

    page.goto(f"{base}/runs/{run_id}/metrics")
    page.get_by_text("writer").first.wait_for()  # 役ごとの集計（UsageBucket）
