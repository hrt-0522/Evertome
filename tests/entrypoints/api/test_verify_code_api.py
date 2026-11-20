"""本ごとのコードの検証の切り替え（#68）。"""

from textbook_creator.common.files import read_json


def test_verify_code_is_off_by_default_and_can_be_turned_on(client, library, headers):
    book = library.create("検証する本", simulate=True)
    base = f"/api/books/{book.id}"
    assert client.get(base).json()["settings"]["verify_code"] is False
    url = f"{base}/settings/verify-code"
    assert client.post(url, json={"enabled": True}).status_code == 403
    response = client.post(url, json={"enabled": True}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["settings"]["verify_code"] is True
    assert read_json(book.paths.meta_path)["verify_code"] is True
