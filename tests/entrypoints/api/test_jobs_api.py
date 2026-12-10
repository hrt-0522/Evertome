"""仕事（長い処理）を読む・取り消す API（#149）。"""

import time

from textbook_creator.domain.jobs import Job
from textbook_creator.entrypoints.bootstrap import open_book


def wait_until(predicate, timeout=30.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("時間内に終わりませんでした")


def test_a_turn_becomes_a_job_that_can_be_read_and_listed(client, library, headers):
    book = library.create("本", simulate=True, book_id="hon")
    base = f"/api/v1/books/{book.id}"
    client.get(f"{base}/intake")
    sent = {**headers, "Idempotency-Key": "turn-0001"}
    accepted = client.post(f"{base}/intake/turns", json={"text": "DevOps の本"}, headers=sent)
    assert accepted.status_code == 202, accepted.text
    job = accepted.json()
    assert (job["kind"], job["book_id"]) == ("intake_turn", "hon")
    assert job["result_url"] == f"{base}/intake"

    done = wait_until(
        lambda: (s := client.get(accepted.headers["Location"]).json())["state"] == "succeeded" and s
    )
    assert done["started_at"] and done["finished_at"]
    # 同じ鍵の送り直しは、同じ仕事を返して二度動かさない
    again = client.post(f"{base}/intake/turns", json={"text": "DevOps の本"}, headers=sent)
    assert again.json()["id"] == job["id"]

    listed = client.get("/api/v1/jobs", params={"book_id": "hon"}).json()
    assert [item["id"] for item in listed["items"]] == [job["id"]]
    assert client.get("/api/v1/jobs", params={"state": "running"}).json()["items"] == []
    assert client.get("/api/v1/jobs/job-0000000000000000-00000000").status_code == 404


def test_a_finished_job_cannot_be_canceled_but_a_left_one_can(client, library, headers):
    book = library.create("本", simulate=True, book_id="hon")
    jobs = open_book(book.root).jobs
    finished = Job("job-0000000000000001-00000000", "chat_turn", "succeeded", "2026-12-10")
    left = Job("job-0000000000000002-00000000", "chat_turn", "running", "2026-12-10")
    jobs.save(finished)
    jobs.save(left)

    refused = client.post(f"/api/v1/jobs/{finished.id}:cancel", headers=headers)
    assert (refused.status_code, refused.json()["code"]) == (409, "job_finished")
    # 新しいチャットの仕事は、動いている仕事が終わるまで断る
    busy = client.post(
        "/api/v1/books/hon/chat/message", json={"text": "やあ", "page": "index"}, headers=headers
    )
    assert busy.status_code == 409, busy.text
    canceled = client.post(f"/api/v1/jobs/{left.id}:cancel", headers=headers)
    assert canceled.json()["state"] == "canceled"
    assert jobs.get(left.id).state == "canceled"
