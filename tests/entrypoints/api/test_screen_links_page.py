"""参照したリンクのページ：見に行った URL を結果・章・役で見て、取れなかったものに絞る（#168）。"""

from link_log_fixtures import fetch_call, reply, write_run

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_visited_links_are_listed_and_failures_can_be_picked_out(page, server, library):
    book = library.create("リンクの本", simulate=True)
    write_run(
        book.root,
        "citation_reviewer-aaa",
        fetch_call("toolu_1", "https://docs.example.org/a", "2026-12-01T00:00:00+00:00")
        + reply("toolu_1", "本文")
        + fetch_call("toolu_2", "https://down.example.org/", "2026-12-02T00:00:00+00:00")
        + reply("toolu_2", "getaddrinfo ENOTFOUND down.example.org", is_error=True),
        chapter_id="ch03",
    )
    page.goto(f"{server.url}/books/{book.id}")
    page.get_by_role("link", name="Visited links").click()
    page.locator("[data-links-totals]").wait_for()

    assert page.locator("[data-link-target]").count() == 2
    page.get_by_role("combobox").first.select_option("problem")
    rows = page.locator("[data-link-target]")
    assert rows.count() == 1
    assert rows.first.get_attribute("data-link-target") == "https://down.example.org/"
    assert "ENOTFOUND" in rows.first.inner_text()
    assert "ch03" in rows.first.inner_text()
