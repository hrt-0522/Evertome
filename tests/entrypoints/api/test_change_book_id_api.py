"""本の ID（books/ の下のフォルダ名）を英語の名前に移す（#207）。

#207 より前の本は、題からフォルダ名を作っていた（例：LLM_入門）。その形の本を手で置いて試す。
"""

import json

from textbook_creator.common.files import read_json

from .conftest import NO_KEY


def legacy_book(library, folder: str, **meta):
    """#207 より前の形の本（題から作ったフォルダ名）を置く。"""
    root = library.books_dir / folder
    root.mkdir(parents=True)
    (root / "book.json").write_text(
        json.dumps({"name": "LLM 入門", "simulate": True, "created_at": "2026-11-23", **meta}),
        encoding="utf-8",
    )
    return library.get(folder)


def move(client, folder: str, new_id: str, headers):
    """読んだときの本の印（ETag）を If-Match に付けて移す。"""
    etag = client.get(f"/api/v1/books/{folder}").headers.get("ETag", '"none"')
    return client.post(
        f"/api/v1/books/{folder}:change-id",
        json={"new_id": new_id},
        headers={**headers, "If-Match": etag},
    )


def test_change_book_id_moves_the_folder_and_the_old_url_still_opens(client, library, headers):
    book = legacy_book(library, "LLM_入門")
    url = "/api/v1/books/LLM_入門:change-id"
    assert client.post(url, json={"new_id": "llm-intro"}, headers=NO_KEY).status_code == 401

    response = move(client, "LLM_入門", "llm-intro", headers)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "id": "llm-intro",
        "former_ids": ["LLM_入門"],
        "publish_slug": "llm-intro",  # 公開用の名前がなかった本は、最初は ID と同じにする
    }
    assert not book.root.exists()
    assert read_json(library.books_dir / "llm-intro" / "book.json")["name"] == "LLM 入門"
    assert [item["book"]["id"] for item in client.get("/api/v1/books").json()["items"]] == [
        "llm-intro"
    ]
    old = client.get("/api/v1/books/LLM_入門")  # 画面の古い URL
    assert old.status_code == 200
    assert old.json()["book"]["id"] == "llm-intro"


def test_change_book_id_keeps_an_existing_publish_slug(client, library, headers):
    legacy_book(library, "AI_Agent_System_Textbook", publish_slug="ai-agent-textbook")
    response = move(client, "AI_Agent_System_Textbook", "ai-agent-system-textbook", headers)
    assert response.status_code == 200, response.text
    assert response.json()["publish_slug"] == "ai-agent-textbook"


def test_change_book_id_refuses_a_bad_or_taken_id_without_moving(client, library, headers):
    book = legacy_book(library, "LLM_入門")
    library.create("DevOps", simulate=True, book_id="devops")
    legacy_book(library, "AI_ML_入門", publish_slug="ai-ml-intro")
    url = "/api/v1/books/LLM_入門:change-id"

    bad = move(client, "LLM_入門", "LLM_入門", headers)
    assert (bad.status_code, bad.json()["code"]) == (422, "validation_failed")
    for taken in ("devops", "ai-ml-intro"):  # ほかの本の ID・公開用の名前
        response = move(client, "LLM_入門", taken, headers)
        assert (response.status_code, response.json()["code"]) == (409, "book_id_taken")
    missing = move(client, "ない本", "x", headers)
    assert missing.status_code == 404
    unsigned = client.post(url, json={"new_id": "llm-intro"}, headers=headers)
    assert (unsigned.status_code, unsigned.json()["code"]) == (422, "validation_failed")
    stale = client.post(url, json={"new_id": "llm-intro"}, headers={**headers, "If-Match": '"old"'})
    assert (stale.status_code, stale.json()["code"]) == (412, "precondition_failed")
    assert book.root.exists()


def test_change_book_id_refuses_a_running_book(client, library, headers):
    book = legacy_book(library, "LLM_入門")
    book.paths.runs_dir.mkdir(parents=True)
    (book.paths.runs_dir / "control.json").write_text(
        json.dumps({"desired": "running", "graph": "write"}), encoding="utf-8"
    )
    response = move(client, "LLM_入門", "llm-intro", headers)
    assert (response.status_code, response.json()["code"]) == (409, "book_busy")
    assert "止まってから移して" in response.json()["detail"]
    assert book.root.exists()
