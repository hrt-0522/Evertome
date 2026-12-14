"""右のチャット欄：使い方の説明役と、修正の聞き取り役（修正項目の案）。"""

import pytest
from book_fixtures import write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.adapters.claude.dialog import ClaudeDialog
from evertome.generation.adapters.claude.session import SessionOutcome
from evertome.generation.application.chat.context import MANUAL_DIR, book_state
from evertome.generation.application.chat.turn import ChatError, ChatTurnRunner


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
    assert options.cwd == str(paths.root)
    # 読めるのは同梱の使い方と本のフォルダだけ。開発用のリポジトリ（docs/ など）は渡さない（#113）
    assert options.add_dirs == [str(MANUAL_DIR)]
    assert MANUAL_DIR.parent.name == "evertome"
    proposal_schema = options.output_format["schema"]["properties"]["proposals"]["items"]
    assert "ch02" in proposal_schema["properties"]["pages"]["items"]["enum"]
    assert str(MANUAL_DIR / "index.md") in prompt
    assert "docs/" not in prompt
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


# ---- 案の種類：章を書き直す・やり直す・見送る（#56、#47 の C2） -------------------


def proposal_runner(paths, proposals):
    output = {"message": "案です", "questions": [], "proposals": proposals}
    return ChatTurnRunner(open_book(paths.root), dialog=ClaudeDialog(fake_session(output, [])))


def stuck_item(paths):
    store = open_book(paths.root).revisions
    item = store.add("human", ["ch01"], "図 1-2 の矢印が逆", request="本文に合わせる")
    store.start_fixing(item.id)
    store.finish(item.id, fixed=False, note="内容の検査で直っていない", max_attempts=1)
    return item


def proposal(kind, pages=(), item_id="", problem="問題", request=""):
    return {
        "kind": kind,
        "item_id": item_id,
        "pages": list(pages),
        "location": "",
        "problem": problem,
        "request": request,
    }


async def test_rewrite_proposal_becomes_a_rewrite_item_for_one_chapter(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    runner = proposal_runner(
        paths,
        [
            proposal("rewrite", ["ch02"], problem="構成から書き直したい"),
            proposal("rewrite", ["ch01", "ch02"], problem="2 章は書き直せない"),
            proposal("rewrite", ["appA"], problem="付録は書き直せない"),
            proposal("rewrite", ["index"], problem="表紙の本文は書き直せる（#80）"),
        ],
    )
    state = await runner.send("2 章を書き直したい", {}, "revise")
    proposals = state["conversation"][-1]["proposals"]
    assert [(entry["kind"], entry["pages"]) for entry in proposals] == [
        ("rewrite", ["ch02"]),
        ("rewrite", ["index"]),
    ]

    runner.accept(proposals[0]["id"])
    item = open_book(paths.root).revisions.items()[0]
    assert (item.kind, item.pages, item.status, item.source) == (
        "rewrite",
        ["ch02"],
        "accepted",
        "chat",
    )


async def test_retry_and_decline_proposals_act_on_existing_items(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    retried, declined = stuck_item(paths), stuck_item(paths)
    runner = proposal_runner(
        paths,
        [
            proposal(
                "retry",
                item_id=retried.id,
                problem="検査は図の凡例を見ていた",
                request="凡例も直す",
            ),
            proposal("decline", item_id=declined.id, problem="もう本文で説明している"),
            proposal("retry", item_id="r0999", problem="ない項目"),
        ],
    )
    state = await runner.send(f"{retried.id} はどうする？", {}, "revise")
    proposals = state["conversation"][-1]["proposals"]
    assert [(entry["kind"], entry["item_id"]) for entry in proposals] == [
        ("retry", retried.id),
        ("decline", declined.id),
    ]  # ない項目を指す案は捨てる
    assert proposals[0]["pages"] == ["ch01"]  # 指した項目のページを付ける

    state = runner.accept(proposals[0]["id"])
    store = open_book(paths.root).revisions
    assert (store.find(retried.id).status, store.find(retried.id).request) == (
        "accepted",
        "凡例も直す",
    )
    assert state["accepted"][proposals[0]["id"]] == retried.id

    runner.accept(proposals[1]["id"])
    gone = store.find(declined.id)
    assert gone.status == "declined"
    assert "もう本文で説明している" in gone.history[-1].note
    assert len(store.items()) == 2  # 新しい項目は作らない


async def test_acting_on_an_item_that_changed_since_is_an_error(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    item = stuck_item(paths)
    runner = proposal_runner(paths, [proposal("retry", item_id=item.id, request="やり直す")])
    state = await runner.send("やり直して", {}, "revise")
    open_book(paths.root).revisions.set_status(item.id, "declined", "人が先に見送った")
    with pytest.raises(ChatError):
        runner.accept(state["conversation"][-1]["proposals"][0]["id"])


def test_schema_has_kind_and_item_id():
    from evertome.generation.application.chat.model import chat_schema

    item = chat_schema(["ch01"])["properties"]["proposals"]["items"]
    assert item["properties"]["kind"]["enum"] == ["fix", "rewrite", "retry", "decline"]
    assert {"kind", "item_id"} <= set(item["required"])


async def test_simulated_chat_proposes_each_kind(tmp_path):
    paths = write_two_chapter_book(tmp_path)
    item = stuck_item(paths)
    runner = ChatTurnRunner(open_book(paths.root), simulate=True)
    said = {
        f"{item.id} は見送って": ("decline", item.id, ["ch01"]),
        f"{item.id} をやり直す": ("retry", item.id, ["ch01"]),
        "ch02 を書き直して": ("rewrite", "", ["ch02"]),
        "ch01 の図が古い": ("fix", "", ["ch01"]),
    }
    for text, expected in said.items():
        state = await runner.send(text, {}, "revise")
        proposal = state["conversation"][-1]["proposals"][0]
        assert (proposal["kind"], proposal["item_id"], proposal["pages"]) == expected


def test_manual_documents_given_to_the_chat_exist():
    """チャットに渡す使い方のページが、同梱の使い方に本当にある（#485：複数ページに分けた）。"""
    from evertome.generation.application.chat.context import DOCUMENTS, documents_section

    assert "index.md" in DOCUMENTS
    assert "faq.md" in DOCUMENTS
    assert "troubleshooting.md" in DOCUMENTS
    missing = [name for name in DOCUMENTS if not (MANUAL_DIR / name).exists()]
    assert missing == []
    assert "節" not in documents_section()  # 前の 1 ファイルの節の番号を案内しない
