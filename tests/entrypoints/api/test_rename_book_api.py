"""本の名前を変える（#72）。ID（フォルダ名）は変えない。"""

from textbook_creator.common.files import read_json


def test_rename_book_changes_the_name_but_not_the_id(client, library, headers):
    book = library.create("仮の題", simulate=True)
    url = f"/api/v1/books/{book.id}/name"
    assert client.post(url, json={"name": "新しい題"}).status_code == 403
    response = client.post(url, json={"name": "新しい題"}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["book"]["name"] == "新しい題"
    assert response.json()["book"]["id"] == book.id
    assert [item["book"]["name"] for item in client.get("/api/v1/books").json()] == ["新しい題"]
    assert read_json(book.paths.meta_path)["display_name"] == "新しい題"


def test_rename_book_refuses_an_empty_name_and_an_unknown_book(client, library, headers):
    book = library.create("本", simulate=True)
    response = client.post(f"/api/v1/books/{book.id}/name", json={"name": "  "}, headers=headers)
    assert response.status_code == 400
    response = client.post("/api/v1/books/ない本/name", json={"name": "題"}, headers=headers)
    assert response.status_code == 404
