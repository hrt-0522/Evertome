"""要件定義の資料を、画面から置く・外す（#71）。

中身はそのまま PUT で送り、名前はパスで渡す（#145）。"""

from urllib.parse import quote

from pdf_fixtures import make_pdf

from .conftest import NO_KEY


def test_place_list_and_remove_a_file(client, library, headers):
    book = library.create("本", simulate=True)
    base = f"/api/v1/books/{book.id}/intake/resources"
    pdf = make_pdf(["Exam Guide Version 1.1"])

    assert client.put(f"{base}/guide.pdf", content=pdf, headers=NO_KEY).status_code == 401
    response = client.put(f"{base}/{quote('試験ガイド.pdf')}", content=pdf, headers=headers)
    assert response.status_code == 200, response.text
    [placed] = response.json()["resources"]
    assert (placed["name"], placed["readable"], placed["pages"]) == ("試験ガイド.pdf", True, 1)
    assert response.json()["conversation"][-1]["text"].startswith(
        "資料を置きました：試験ガイド.pdf"
    )
    assert (book.paths.requirements_dir / "resources" / "試験ガイド.pdf").read_bytes() == pdf

    listed = client.get(f"/api/v1/books/{book.id}/intake").json()["resources"]
    assert [item["name"] for item in listed] == ["試験ガイド.pdf"]

    response = client.delete(f"{base}/{quote('試験ガイド.pdf')}", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["resources"] == []
    assert client.delete(f"{base}/{quote('試験ガイド.pdf')}", headers=headers).status_code == 404


def test_any_kind_of_file_can_be_placed(client, library, headers):
    book = library.create("本", simulate=True)
    base = f"/api/v1/books/{book.id}/intake/resources"
    for name, data in [
        ("notes.md", "# メモ".encode()),
        ("figure.png", b"\x89PNG"),
        ("a.docx", b"PK\x03\x04\x00"),
    ]:
        assert client.put(f"{base}/{name}", content=data, headers=headers).status_code == 200
    kinds = {
        item["name"]: (item["kind"], item["readable"])
        for item in client.get(f"/api/v1/books/{book.id}/intake").json()["resources"]
    }
    assert kinds == {
        "a.docx": ("other", False),
        "figure.png": ("image", True),
        "notes.md": ("text", True),
    }


def test_bad_names_and_unknown_books_are_refused(client, library, headers):
    book = library.create("本", simulate=True)
    base = f"/api/v1/books/{book.id}/intake/resources"
    hidden = client.put(f"{base}/.hidden", content=b"x", headers=headers)
    assert (hidden.status_code, hidden.json()["code"]) == (400, "invalid_resource")
    assert client.put(f"{base}/a%01b", content=b"x", headers=headers).status_code == 422
    missing = client.put(
        "/api/v1/books/ない本/intake/resources/a.txt", content=b"x", headers=headers
    )
    assert missing.status_code == 404
