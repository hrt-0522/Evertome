"""変化のイベントの API（#150）。JSON で読む口と、SSE で流す口。"""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from evertome.entrypoints.api.routers.events import stream
from evertome.generation.application.events import EventLog

from .conftest import AUTH


@pytest.fixture
def client(app) -> TestClient:
    """このファイルは見回りを手で回すので、サーバーを起動しない。

    起動すると、サーバーの見回りも同時に回る。見回りは「集める」と「比べて当てはめる」の間に
    もう一方が入ると、古い集めた結果を当てはめて、起きていないイベントを出す（#270）。
    """
    return TestClient(app, headers=AUTH)


def scan(client):
    asyncio.run(client.app.state.api.watcher.scan())


def test_changes_in_a_book_folder_come_back_as_events(client, library):
    book = library.create("本", simulate=True, book_id="hon")
    other = library.create("別の本", simulate=True, book_id="betsu")
    scan(client)
    start = client.get("/api/v1/events").json()
    assert start["items"] == [] and start["resync"] is False

    (book.root / "chat").mkdir(exist_ok=True)
    (book.root / "chat" / "conversation.jsonl").write_text("{}\n", encoding="utf-8")
    (other.root / "revise").mkdir(exist_ok=True)
    (other.root / "revise" / "items.json").write_text("[]", encoding="utf-8")
    scan(client)

    after = str(start["last_event_id"])
    page = client.get("/api/v1/events", params={"after": after}).json()
    assert {(item["type"], item["book_id"]) for item in page["items"]} == {
        ("chat.updated", "hon"),
        ("revisions.updated", "betsu"),
    }
    assert page["last_event_id"] == page["items"][-1]["id"]
    only = client.get("/api/v1/events", params={"after": after, "book_id": "hon"}).json()
    assert [item["type"] for item in only["items"]] == ["chat.updated"]
    assert only["items"][0]["data"]["run_id"] is None


def test_an_unknown_starting_point_asks_for_a_resync(client):
    page = client.get("/api/v1/events", params={"after": "1"}).json()
    assert page["resync"] is True and page["items"] == []
    assert client.get("/api/v1/events", params={"book_id": "nai"}).status_code == 404
    assert client.get("/api/v1/events", params={"after": "x"}).status_code == 422


def read_stream(log, book_id, start, count, publish=()):
    """流れの最初の count 件を読む（publish は、つないだあとに出すイベント）。"""

    async def scenario():
        frames = []
        generator = stream(log, book_id, start, heartbeat=0.01)
        async for frame in generator:
            frames.append(frame)
            if len(frames) == 1:
                for args in publish:
                    log.publish(*args)
            if len(frames) >= count:
                break
        await generator.aclose()
        return frames

    return asyncio.run(scenario())


def test_the_stream_replays_from_the_last_id_then_follows_new_events():
    log = EventLog(first_id=10)
    log.publish("chat.updated", "hon", {})
    log.publish("chat.updated", "betsu", {})
    frames = read_stream(log, "hon", 9, 3, publish=[("job.updated", "hon", {"job_id": "j"})])
    assert frames[0].startswith("retry:")
    assert frames[1].startswith("id: 10\nevent: chat.updated\n")
    assert frames[2].startswith("id: 12\nevent: job.updated\n")
    message = json.loads(frames[2].split("data: ", 1)[1])
    assert message["data"]["job_id"] == "j" and message["book_id"] == "hon"


def test_the_stream_asks_for_a_resync_and_keeps_the_line_alive():
    log = EventLog(first_id=10)
    frames = read_stream(log, None, 3, 3)
    assert frames[1].startswith("id: 9\nevent: resync\n")
    assert frames[2] == ": keepalive\n\n"
