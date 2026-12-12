"""本をまたいだ状態の API（#379）：本ごとの行・待ちで絞る・あなたの番の数。"""


def test_every_book_has_a_row_and_your_turn_is_counted_over_all(client, library):
    library.create("一冊め", book_id="first-book")
    library.create("二冊め", book_id="second-book")
    board = client.get("/api/v1/status").json()
    rows = {row["book_id"]: row for row in board["items"]}
    assert set(rows) == {"first-book", "second-book"}
    first = rows["first-book"]
    assert first["title"] == "一冊め"
    assert [item["id"] for item in first["your_turn"]] == ["requirements"]
    assert [wait["kind"] for wait in first["waits"]] == ["person"]
    assert first["place"] is None and first["set_aside"] == 0
    assert board["your_turn"] == 2


def test_filter_by_wait_keeps_the_count(client, library):
    library.create("一冊め", book_id="first-book")
    board = client.get("/api/v1/status", params={"wait": "quota"}).json()
    assert board["items"] == [] and board["your_turn"] == 1
    assert client.get("/api/v1/status", params={"wait": "nothing"}).status_code == 422


def test_the_book_summary_carries_your_turn(client, library):
    library.create("一冊め", book_id="first-book")
    summary = client.get("/api/v1/books/first-book").json()
    assert [item["id"] for item in summary["your_turn"]] == ["requirements"]
