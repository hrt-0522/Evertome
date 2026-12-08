"""右のチャット欄の API：発言を送る・案を修正項目にする（作り物の本で）。"""

import time

from book_fixtures import write_two_chapter_book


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
    assert client.post(f"{base}/chat/message", json={"text": "x"}).status_code == 403
    empty = client.post(f"{base}/chat/message", json={"text": " "}, headers=headers)
    assert empty.status_code == 400

    sent = client.post(
        f"{base}/chat/message",
        json={"text": "ch01 の説明が短い", "page": "revise"},
        headers=headers,
    )
    assert sent.status_code == 200, sent.text
    state = wait_until_idle(client, base)
    assert state["error"] is None
    proposal = state["conversation"][-1]["proposals"][0]

    accepted = client.post(f"{base}/chat/proposals/{proposal['id']}/accept", headers=headers)
    assert accepted.status_code == 200, accepted.text
    item_id = accepted.json()["accepted"][proposal["id"]]
    items = client.get(f"{base}/revisions").json()["items"]
    assert [(item["id"], item["source"], item["status"]) for item in items] == [
        (item_id, "chat", "accepted")
    ]
    again = client.post(f"{base}/chat/proposals/{proposal['id']}/accept", headers=headers)
    assert again.status_code == 400
