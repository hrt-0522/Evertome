"""右のチャット欄：使い方の説明役と、修正の聞き取り役（修正項目の案）。"""

import pytest
from book_fixtures import write_two_chapter_book

from textbook_creator.adapters.claude.dialog import ClaudeDialog
from textbook_creator.adapters.claude.session import SessionOutcome
from textbook_creator.application.chat.context import REPOSITORY_ROOT, book_state
from textbook_creator.application.chat.turn import ChatError, ChatTurnRunner
from textbook_creator.entrypoints.bootstrap import open_book


def fake_session(output, calls):
    async def run(prompt, options, log_path):
        calls.append((prompt, options, log_path))
        return SessionOutcome(
            status="ok",
            log_path=log_path,
            started_at="2026-11-10T00:00:00.000+00:00",
            ended_at="2026-11-10T00:00:01.000+00:00",
            structured_output=output,
        )

    return run


async def test_simulated_chat_proposes_only_on_the_revise_page_and_accepts_once(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    runner = ChatTurnRunner(open_book(paths.root), simulate=True)

    state = await runner.send("仕上げはどう始める？", {}, "book")
    agent = state["conversation"][-1]
    assert agent["role"] == "agent" and agent["proposals"] == []
    assert not state["busy"]

    state = await runner.send("ch02 の見出しに番号がない", {}, "revise")
    proposal = state["conversation"][-1]["proposals"][0]
    assert proposal["pages"] == ["ch02"] and proposal["id"] == "c002-1"
    assert open_book(paths.root).revisions.items() == []  # 押すまでは修正項目にならない

    state = runner.accept(proposal["id"])
    item = open_book(paths.root).revisions.items()[0]
    assert (item.source, item.status, item.pages) == ("chat", "accepted", ["ch02"])
    assert state["accepted"] == {proposal["id"]: item.id}
    with pytest.raises(ChatError):
        runner.accept(proposal["id"])  # 同じ案を 2 回は修正項目にしない
    with pytest.raises(ChatError):
        runner.accept("c999-1")

    # 会話は本ごとに残る
    assert len(ChatTurnRunner(open_book(paths.root)).state()["conversation"]) == len(
        state["conversation"]
    )


async def test_real_turn_reads_only_and_drops_unknown_pages(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    calls = []
    output = {
        "message": "直す案を作りました",
        "questions": [],
        "proposals": [
            {"pages": ["ch01", "ch99"], "location": "1.1", "problem": "短い", "request": "足す"},
            {"pages": ["ch99"], "location": "", "problem": "ない章", "request": ""},
        ],
    }
    runner = ChatTurnRunner(open_book(paths.root), dialog=ClaudeDialog(fake_session(output, calls)))
    state = await runner.send("1.1 が短い", {}, "revise")

    prompt, options, log_path = calls[0]
    assert options.allowed_tools == ["Read", "Glob", "Grep"]  # 書き換える道具は持たない
    assert options.permission_mode == "dontAsk"
    assert options.cwd == str(paths.root) and str(REPOSITORY_ROOT) in options.add_dirs
    proposal_schema = options.output_format["schema"]["properties"]["proposals"]["items"]
    assert "ch02" in proposal_schema["properties"]["pages"]["items"]["enum"]
    assert str(REPOSITORY_ROOT / "docs" / "manual.md") in prompt
    assert "修正の聞き取り役" in prompt
    assert log_path.parent == paths.chat_dir / "sessions"

    proposals = state["conversation"][-1]["proposals"]
    assert [proposal["pages"] for proposal in proposals] == [["ch01"]]  # ない章は捨てる

    # 修正のページ以外では、案が返ってきても捨てる
    state = await runner.send("使い方を教えて", {}, "finish")
    assert state["conversation"][-1]["proposals"] == []
    assert "proposals は空にする" in calls[1][0]


async def test_failed_turn_is_recorded_and_clears_busy(tmp_path):
    paths = write_two_chapter_book(tmp_path)

    async def broken(prompt, options, log_path):
        return SessionOutcome(
            status="unavailable",
            log_path=log_path,
            started_at="2026-11-10T00:00:00.000+00:00",
            ended_at="2026-11-10T00:00:01.000+00:00",
        )

    runner = ChatTurnRunner(open_book(paths.root), dialog=ClaudeDialog(broken))
    with pytest.raises(RuntimeError, match="利用枠"):
        await runner.send("こんにちは", {}, "book")
    state = runner.state()
    assert not state["busy"]
    assert state["conversation"][-1]["role"] == "system"


def test_book_state_tells_the_phase_and_counts(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    open_book(paths.root).revisions.add("human", ["ch01"], "直す")
    state = book_state(open_book(paths.root))
    assert state["次の Start で動くフェーズ"] == "実行"
    assert state["修正項目"] == {"あなたの判断待ち": 0, "振り分け待ち": 0, "採用": 1}
    # 画面の上の帯と同じ、ループの指示と最後の知らせ（まだ動かしていない）
    assert state["ループ"]["指示"] == ""
