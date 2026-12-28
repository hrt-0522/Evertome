"""1 冊の記録が読めなくても、本の一覧はほかの本を出す。"""

from book_fixtures import write_two_chapter_book

from evertome.common.files import write_json_atomic


def test_one_unreadable_book_does_not_hide_the_others(client, library):
    good, broken = library.create("読める本"), library.create("読めない本")
    for book in (good, broken):
        write_two_chapter_book(book.root)
    # この道具の知らない状態（新しい道具が書いた記録や、壊れた記録）
    write_json_atomic(broken.paths.finish_state_path, {"status": "知らない状態"})

    response = client.get("/api/v1/books")
    assert response.status_code == 200
    items = {item["book"]["name"]: item for item in response.json()["items"]}
    assert items["読める本"]["error"] is None and items["読める本"]["writing"]
    assert "記録を読めません" in items["読めない本"]["error"]
    assert items["読めない本"]["finish"] is None and items["読めない本"]["your_turn"] == []
