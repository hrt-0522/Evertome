"""本の名前を変える（#72）。ID（フォルダ名）は変えない。読んだあとに直されていたら断る（#144）。"""

from textbook_creator.common.files import read_json

from .conftest import NO_KEY


def etag_of(client, book_id: str) -> str:
    return client.get(f"/api/v1/books/{book_id}").headers["ETag"]


def test_rename_book_changes_the_name_but_not_the_id(client, library, headers):
    book = library.create("仮の題", simulate=True)
    url = f"/api/v1/books/{book.id}"
    etag = etag_of(client, book.id)
    assert client.patch(url, json={"name": "新しい題"}, headers=NO_KEY).status_code == 401
    response = client.patch(url, json={"name": "新しい題"}, headers={**headers, "If-Match": etag})
    assert response.status_code == 200, response.text
    assert response.json()["book"]["name"] == "新しい題"
    assert response.json()["book"]["id"] == book.id
    assert response.headers["ETag"] == response.json()["etag"] != etag
    listed = client.get("/api/v1/books").json()["items"]
    assert [item["book"]["name"] for item in listed] == ["新しい題"]
    assert read_json(book.paths.meta_path)["display_name"] == "新しい題"


def test_rename_needs_the_current_etag(client, library, headers):
    book = library.create("本", simulate=True)
    url = f"/api/v1/books/{book.id}"
    missing = client.patch(url, json={"name": "題"}, headers=headers)
    assert (missing.status_code, missing.json()["code"]) == (422, "validation_failed")
    old = etag_of(client, book.id)
    client.patch(url, json={"name": "先に直した題"}, headers={**headers, "If-Match": old})
    stale = client.patch(url, json={"name": "後の題"}, headers={**headers, "If-Match": old})
    assert (stale.status_code, stale.json()["code"]) == (412, "precondition_failed")
    assert read_json(book.paths.meta_path)["display_name"] == "先に直した題"


def test_rename_book_refuses_an_empty_name_and_an_unknown_book(client, library, headers):
    book = library.create("本", simulate=True)
    with_etag = {**headers, "If-Match": etag_of(client, book.id)}
    response = client.patch(f"/api/v1/books/{book.id}", json={"name": "  "}, headers=with_etag)
    assert (response.status_code, response.json()["code"]) == (422, "validation_failed")
    response = client.patch("/api/v1/books/ない本", json={"name": "題"}, headers=with_etag)
    assert response.status_code == 404
