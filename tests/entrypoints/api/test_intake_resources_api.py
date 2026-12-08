"""要件定義の資料を、画面から置く・外す（#71）。中身はそのまま送り、名前は ?name= で渡す。"""

from urllib.parse import quote

from pdf_fixtures import make_pdf


def test_place_list_and_remove_a_file(client, library, headers):
    book = library.create("本", simulate=True)
    base = f"/api/v1/books/{book.id}/intake/resources"
    pdf = make_pdf(["Exam Guide Version 1.1"])

    assert client.post(f"{base}?name=guide.pdf", content=pdf).status_code == 403
    response = client.post(f"{base}?name={quote('試験ガイド.pdf')}", content=pdf, headers=headers)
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
        assert client.post(f"{base}?name={name}", content=data, headers=headers).status_code == 200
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
    assert client.post(f"{base}?name=.hidden", content=b"x", headers=headers).status_code == 400
    assert client.post(base, content=b"x", headers=headers).status_code == 422  # 名前がない
    assert (
        client.post(
            "/api/v1/books/ない本/intake/resources?name=a.txt", content=b"x", headers=headers
        ).status_code
        == 404
    )
