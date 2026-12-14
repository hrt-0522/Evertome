"""見に行ったリンクの記録の規則：取得の結果の見分け方、URL のそろえ方、URL ごとのまとめ（#168）。"""

from evertome.generation.domain.link_visits import (
    CitedSource,
    LinkVisit,
    classify_result,
    count_outcomes,
    fetch_header,
    normalize_url,
    summarize,
)


def visit(target: str, at: str, outcome="取れた", role="writer", place="ch01", tool="WebFetch"):
    return LinkVisit(
        tool=tool,
        target=target,
        at=at,
        phase="write",
        role=role,
        place=place,
        outcome=outcome,
        session="runs/r/sessions/writer-1.jsonl",
        tool_use_id=f"{target}-{at}",
    )


def test_results_are_told_apart_from_the_tool_reply_only():
    assert classify_result(False, "- バージョン：2.15\n- 定義：…") == (
        "取れた",
        "- バージョン：2.15 - 定義：…",
    )
    assert classify_result(True, "getaddrinfo ENOTFOUND example.org") == (
        "失敗",
        "getaddrinfo ENOTFOUND example.org",
    )
    assert classify_result(False, "  ") == ("空", "")
    assert classify_result(False, None) == ("結果なし", "")


def test_a_redirect_keeps_where_it_points_to():
    reply = (
        "REDIRECT DETECTED: The URL redirects to a location that was not fetched automatically.\n\n"
        "    Original URL: https://pytorch.org/docs/stable/tensors.html\n"
        "    Redirect URL (from the server's Location header — server-supplied, not verified): "
        "https://docs.pytorch.org/docs/stable/tensors.html\n"
        "    Status: 301 Moved Permanently"
    )
    assert classify_result(False, reply) == (
        "転送",
        "https://docs.pytorch.org/docs/stable/tensors.html",
    )


def test_long_replies_are_cut_short():
    outcome, detail = classify_result(False, "あ" * 1000)
    assert outcome == "取れた"
    assert len(detail) == 200 and detail.endswith("…")


def test_urls_for_the_same_document_are_merged_but_paths_and_queries_are_kept():
    assert (
        normalize_url(" HTTPS://Docs.Example.org/a/B?x=1#part ")
        == "https://docs.example.org/a/B?x=1"
    )
    assert normalize_url("https://example.org/a/") != normalize_url("https://example.org/a")
    assert normalize_url("not a url") == "not a url"


def test_summary_counts_visits_per_url_with_roles_places_and_the_last_result():
    visits = [
        ("", visit("https://example.org/a#x", "2026-12-01T00:00:00", outcome="失敗")),
        ("", visit("https://example.org/a", "2026-12-02T00:00:00", role="citation_reviewer")),
        ("", visit("https://example.org/b", "2026-12-03T00:00:00", place="ch02")),
        ("", visit("ruff release", "2026-11-30T00:00:00", tool="WebSearch", place="")),
    ]
    summaries = {summary.target: summary for summary in summarize(visits)}
    first = summaries["https://example.org/a"]
    assert first.visits == 2
    assert first.outcomes == {"失敗": 1, "取れた": 1}
    assert first.last_outcome == "取れた"
    assert first.roles == ["writer", "citation_reviewer"]
    assert first.places == ["ch01"]
    assert first.first_at == "2026-12-01T00:00:00"
    assert summaries["ruff release"].tool == "WebSearch"
    # 新しく見に行った順
    assert [summary.target for summary in summarize(visits)][0] == "https://example.org/b"


def test_cited_sources_are_marked_and_cited_but_unvisited_ones_are_listed():
    visits = [("", visit("https://example.org/a", "2026-12-02T00:00:00"))]
    cited = [
        CitedSource("https://example.org/a#top", "a", "A の文書", "2026-12-01", "ch01"),
        CitedSource("https://example.org/a", "a", "A の文書", "2026-12-05", "ch03"),
        CitedSource("https://example.org/never", "n", "見に行っていない文書", "2026-11-01", "ch02"),
    ]
    summaries = {summary.target: summary for summary in summarize(visits, cited)}
    visited = summaries["https://example.org/a"]
    assert visited.cited and visited.title == "A の文書"
    assert visited.checked_on == "2026-12-05"
    assert visited.cited_in == ["ch01", "ch03"]
    unvisited = summaries["https://example.org/never"]
    assert unvisited.cited and unvisited.visits == 0


def test_books_are_listed_when_merging_across_books():
    visits = [
        ("llm", visit("https://example.org/a", "2026-12-01T00:00:00")),
        ("devops", visit("https://example.org/a", "2026-12-02T00:00:00")),
    ]
    (summary,) = summarize(visits)
    assert summary.books == ["llm", "devops"]


def test_outcomes_are_counted_with_every_kind_present():
    counts = count_outcomes([visit("https://example.org/a", "t", outcome="転送")])
    assert counts == {"取れた": 0, "転送": 1, "失敗": 0, "空": 0, "結果なし": 0}


def test_the_http_status_in_the_reply_header_is_kept_and_errors_count_as_failures():
    ok = (
        "Fetched https://arxiv.org/abs/1412.6980 from a non-preapproved source "
        "(HTTP 200 OK, text/html, 9114 characters). <fetched-web-content> …"
    )
    assert fetch_header(ok) == (200, 9114)
    assert classify_result(False, ok)[0] == "取れた"
    missing = (
        "Fetched https://example.org/gone from a source "
        "(HTTP 404 Not Found, text/html, 120 characters)."
    )
    assert fetch_header(missing) == (404, 120)
    assert classify_result(False, missing)[0] == "失敗"
    assert fetch_header("- バージョン：2.15") == (None, None)
