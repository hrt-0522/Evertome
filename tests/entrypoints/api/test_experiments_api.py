"""問題のセットから、組み合わせごとに実験の本を作る（#523）。"""

from evertome.common.files import read_json


def start(client, headers, **fields):
    body = {
        "problem_set": "git-basics@1",
        "lineups": ["writers-opus", "writers-haiku"],
        "copies": 2,
        "simulate": True,
        "start": False,
        **fields,
    }
    return client.post("/api/v1/experiments", json=body, headers=headers)


def test_problem_sets_are_listed(client):
    response = client.get("/api/v1/problem-sets")
    assert response.status_code == 200, response.text
    refs = [item["ref"] for item in response.json()["items"]]
    assert "git-basics@1" in refs


def test_an_experiment_makes_books_per_lineup_and_copy(client, headers, library):
    response = start(client, headers)
    assert response.status_code == 201, response.text
    books = response.json()["books"]
    assert [book["id"] for book in books] == [
        "x-git-basics-v1-writers-opus-1",
        "x-git-basics-v1-writers-opus-2",
        "x-git-basics-v1-writers-haiku-1",
        "x-git-basics-v1-writers-haiku-2",
    ]
    for book in books:
        assert book["experiment"] is True
        assert book["problem_set"] == "git-basics@1"
        meta = read_json(library.books_dir / book["id"] / "book.json")
        assert meta["problem_set"] == "git-basics@1"
        assert meta["model_lineup"] in ("writers-opus", "writers-haiku")
        # 要件書は問題のセットのものがそのまま確定している（会話はしない）
        intake = client.get(f"/api/v1/books/{book['id']}/intake").json()
        assert intake["versions"][-1]["number"] == 1
    assert response.json()["problem_set"]["digest"]


def test_the_same_experiment_twice_is_refused_without_making_anything(client, headers, library):
    assert start(client, headers).status_code == 201
    before = sorted(path.name for path in library.books_dir.iterdir())
    again = start(client, headers, lineups=["writers-sonnet", "writers-opus"])
    assert again.status_code == 409, again.text
    assert sorted(path.name for path in library.books_dir.iterdir()) == before


def test_an_unknown_problem_set_is_refused(client, headers):
    response = start(client, headers, problem_set="no-such-set@1")
    assert response.status_code == 404, response.text


def test_copies_and_lineups_are_bounded(client, headers):
    assert start(client, headers, copies=0).status_code == 422
    assert start(client, headers, copies=4).status_code == 422
    assert start(client, headers, lineups=[]).status_code == 422
    assert start(client, headers, lineups=["writers-gpt"]).status_code == 422
