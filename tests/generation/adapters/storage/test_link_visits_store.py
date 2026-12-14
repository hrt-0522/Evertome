"""見に行ったリンクの記録の読み書き：生ログから拾う、役と章をトレースから付ける、増えた分だけ読む（#168）。"""

from link_log_fixtures import RUN, fetch_call, line, reply, search_call, write_run

from evertome.generation.adapters.storage.link_visits import LinkVisitLog
from evertome.generation.domain.layout import BookPaths


def test_fetches_and_searches_are_picked_with_role_chapter_and_result(tmp_path):
    write_run(
        tmp_path,
        "writer-aaa",
        fetch_call("toolu_1", "https://docs.example.org/a", "2026-11-22T18:28:47.340+00:00")
        + line({"type": "SystemMessage", "subtype": "init"})
        + fetch_call("toolu_2", "https://down.example.org", "2026-11-22T18:29:00.000+00:00")
        + reply("toolu_1", "- バージョン：2.15")
        + reply("toolu_2", "getaddrinfo ENOTFOUND down.example.org", is_error=True)
        + search_call("toolu_3", "pytorch 2.15 release", "2026-11-22T18:30:00.000+00:00")
        + reply("toolu_3", [{"type": "text", "text": "Links: …"}]),
    )
    log = LinkVisitLog(BookPaths(tmp_path))
    assert log.refresh() == 3
    first, second, third = log.visits()
    assert (first.tool, first.target, first.outcome, first.detail) == (
        "WebFetch",
        "https://docs.example.org/a",
        "取れた",
        "- バージョン：2.15",
    )
    assert (first.phase, first.role, first.place, first.prompt) == (
        "write",
        "writer",
        "ch01",
        "バージョンを確かめる",
    )
    assert first.session == f"runs/{RUN}/sessions/writer-aaa.jsonl"
    assert (second.outcome, second.detail) == ("失敗", "getaddrinfo ENOTFOUND down.example.org")
    assert (third.tool, third.target, third.outcome) == (
        "WebSearch",
        "pytorch 2.15 release",
        "取れた",
    )


def test_only_logs_that_grew_are_read_again_and_nothing_is_counted_twice(tmp_path):
    session = write_run(
        tmp_path, "citation_reviewer-bbb", fetch_call("toolu_1", "https://a.example.org", "t1")
    )
    log = LinkVisitLog(BookPaths(tmp_path))
    assert log.refresh() == 1
    assert log.visits()[0].outcome == "結果なし"  # 動いている途中で、返事がまだない
    assert log.refresh() == 0
    with session.open("a", encoding="utf-8") as file:
        file.write(reply("toolu_1", "本文") + fetch_call("toolu_2", "https://b.example.org", "t2"))
    log.refresh()
    visits = log.visits()
    assert [(visit.target, visit.outcome) for visit in visits] == [
        ("https://a.example.org", "取れた"),
        ("https://b.example.org", "結果なし"),
    ]


def test_the_record_stays_when_the_raw_logs_are_gone(tmp_path):
    session = write_run(tmp_path, "writer-ccc", fetch_call("toolu_1", "https://a.example.org", "t"))
    log = LinkVisitLog(BookPaths(tmp_path))
    log.refresh()
    session.unlink()
    assert log.refresh() == 0
    assert [visit.target for visit in log.visits()] == ["https://a.example.org"]


def test_requirements_and_chat_sessions_are_named_by_their_phase(tmp_path):
    for folder in ("requirements", "chat"):
        sessions = tmp_path / folder / "sessions"
        sessions.mkdir(parents=True)
        (sessions / "turn-001.jsonl").write_text(
            fetch_call(f"toolu_{folder}", "https://a.example.org", "t")
            + reply(f"toolu_{folder}", "x"),
            encoding="utf-8",
        )
    log = LinkVisitLog(BookPaths(tmp_path))
    log.refresh()
    assert sorted((visit.phase, visit.role, visit.place) for visit in log.visits()) == [
        ("チャット", "チャット", ""),
        ("要件定義", "要件定義", ""),
    ]


def test_a_session_without_a_span_takes_its_role_from_the_file_name(tmp_path):
    run_dir = tmp_path / "runs" / "20261201-000000-revise-abcd" / "sessions"
    run_dir.mkdir(parents=True)
    (run_dir / "fixer-123.jsonl").write_text(
        fetch_call("toolu_1", "https://a.example.org", "t"), encoding="utf-8"
    )
    log = LinkVisitLog(BookPaths(tmp_path))
    log.refresh()
    (only,) = log.visits()
    assert (only.phase, only.role, only.place) == ("revise", "fixer", "")
