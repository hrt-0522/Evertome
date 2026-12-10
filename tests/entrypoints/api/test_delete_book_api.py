"""本を消す操作（DELETE /api/v1/books/{book_id}）。本のフォルダは books/.trash/ に移る。"""

import asyncio


def test_delete_moves_the_book_to_the_trash_and_leaves_other_books(client, library, headers):
    book = library.create("消す本", simulate=True, book_id="delete-me")
    other = library.create("残す本", simulate=True, book_id="keep-me")

    response = client.delete(f"/api/v1/books/{book.id}", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == "delete-me"
    assert body["moved_to"].startswith(".trash/delete-me-")
    assert (library.books_dir / body["moved_to"] / "book.json").exists()
    assert not book.root.exists()
    assert [listed["book"]["id"] for listed in client.get("/api/v1/books").json()["items"]] == [
        other.id
    ]
    assert client.get(f"/api/v1/books/{book.id}").status_code == 404


def test_delete_needs_the_page_token(client, library):
    book = library.create("本", simulate=True)
    assert client.delete(f"/api/v1/books/{book.id}").status_code == 403
    assert book.root.exists()


def test_delete_an_unknown_book_is_404(client, headers):
    assert client.delete("/api/v1/books/ない本", headers=headers).status_code == 404
    assert client.delete("/api/v1/books/.trash", headers=headers).status_code == 404


def test_delete_refuses_a_book_told_to_run(client, library, headers):
    book = library.create("本", simulate=True)
    client.app.state.api.supervisor.save_state(book, desired="running")
    response = client.delete(f"/api/v1/books/{book.id}", headers=headers)
    assert response.status_code == 409
    assert "Start で動かす指示になっています" in response.json()["detail"]
    assert book.root.exists()


def test_delete_refuses_while_the_chat_agent_is_thinking(client, library, headers):
    book = library.create("本", simulate=True)
    jobs = client.app.state.api.chat_jobs

    async def thinking() -> None:
        await asyncio.sleep(3600)

    loop = asyncio.new_event_loop()
    try:
        jobs.tasks[book.id] = loop.create_task(thinking())
        response = client.delete(f"/api/v1/books/{book.id}", headers=headers)
    finally:
        jobs.tasks[book.id].cancel()
        loop.run_until_complete(asyncio.sleep(0))
        loop.close()
    assert response.status_code == 409
    assert "チャットのエージェントが考えている途中です" in response.json()["detail"]
    assert book.root.exists()
