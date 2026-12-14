"""右のチャット欄の API：発言を送る・案を修正項目にする（作り物の本で）。"""

import time

from book_fixtures import write_two_chapter_book

from .conftest import NO_KEY, run_job


def wait_until_idle(client, base):
    for _ in range(100):
        state = client.get(f"{base}/chat").json()
        if not state["busy"]:
            return state
        time.sleep(0.05)
    raise AssertionError("チャットが終わりませんでした")


def test_chat_proposal_becomes_an_accepted_revision_item(client, library, headers):
    book = library.create("チャットの本", simulate=True)
    write_two_chapter_book(book.root)
    base = f"/api/v1/books/{book.id}"

    assert client.get(f"{base}/chat").json()["conversation"] == []
    assert (
        client.post(f"{base}/chat/messages", json={"text": "x"}, headers=NO_KEY).status_code == 401
    )
    empty = client.post(f"{base}/chat/messages", json={"text": " "}, headers=headers)
    assert empty.status_code == 422
    assert "何か書いてください" in empty.json()["detail"]
    unknown_page = client.post(
        f"{base}/chat/messages", json={"text": "x", "page": "nowhere"}, headers=headers
    )
    assert unknown_page.status_code == 422

    sent = client.post(
        f"{base}/chat/messages",
        json={"text": "ch01 の説明が短い", "page": "revise"},
        headers=headers,
    )
    # 答えは仕事（202 と Location）で受け付け、終わったら GET /chat で読む（#269）
    job = run_job(client, sent)
    assert (job["kind"], job["result_url"]) == ("chat_turn", f"{base}/chat")
    state = wait_until_idle(client, base)
    assert state["error"] is None
    user, agent = state["conversation"]
    assert (user["role"], user["page"], user["text"]) == ("user", "revise", "ch01 の説明が短い")
    proposal = agent["proposals"][0]

    url = f"{base}/chat/proposals/{proposal['id']}:accept"
    assert client.post(url, headers=NO_KEY).status_code == 401
    accepted = client.post(url, headers=headers)
    assert accepted.status_code == 200, accepted.text
    item_id = accepted.json()["accepted"][proposal["id"]]
    items = client.get(f"{base}/revisions").json()["items"]
    assert [(item["id"], item["source"], item["status"]) for item in items] == [
        (item_id, "chat", "accepted")
    ]
    again = client.post(url, headers=headers)
    assert (again.status_code, again.json()["code"]) == (409, "proposal_accepted")
    missing = client.post(f"{base}/chat/proposals/c999-1:accept", headers=headers)
    assert (missing.status_code, missing.json()["code"]) == (404, "proposal_missing")


def test_old_conversation_records_are_returned_in_the_current_shape(client, library):
    """前のバージョンが書いた会話（案に種類がない、知らないページ など）も、今の型で返す。"""
    book = library.create("古い会話の本", simulate=True)
    path = book.paths.root / "chat" / "conversation.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        '{"role": "user", "time": "t1", "text": "相談", "page": "old-page", "answers": {"q1": 3}}\n'
        '{"role": "agent", "time": "t2", "text": "案です", "proposals": '
        '[{"id": "c001-1", "pages": ["ch01"], "problem": "短い"}], "extra": 1}\n',
        encoding="utf-8",
    )
    response = client.get(f"/api/v1/books/{book.id}/chat")
    assert response.status_code == 200, response.text
    user, agent = response.json()["conversation"]
    assert (user["page"], user["answers"]) == (None, {"q1": "3"})
    assert agent["proposals"][0]["kind"] == "fix"


def test_pages_in_the_contract_match_the_page_labels():
    from typing import get_args

    from evertome.generation.application.chat.context import PAGE_LABELS, ChatPage

    assert set(get_args(ChatPage)) == set(PAGE_LABELS)


def test_page_labels_start_with_the_english_menu_names():
    """チャット欄の役は、画面の左の案内と同じ英語の名前でページを呼ぶ（#393、ADR 0065）。"""
    from evertome.generation.application.chat.context import PAGE_LABELS

    expected = {
        "books": "Books",
        "settings": "Settings",
        "status": "Status",
        "traces": "Traces",
        "book": "Overview",
        "intake": "Requirements",
        "docs": "Design docs",
        "chapters": "Chapters",
        "runs": "Runs",
        "outputs": "Artifacts",
        "releases": "Releases",
        "changes": "Changelog",
        "finish": "Polish",
        "revise": "Revisions",
        "ledger": "Decisions",
        "links": "Visited links",
        "bookSettings": "Settings",
    }
    for page, name in expected.items():
        assert PAGE_LABELS[page].startswith(f"{name}（"), page
