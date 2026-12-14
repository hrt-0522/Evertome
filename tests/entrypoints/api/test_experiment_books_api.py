"""実験の本を作る（#521）。本番の本は production の組み合わせだけ。組み合わせは作るときに決める。"""

from evertome.common.files import read_json
from evertome.generation.application.app import build_registry
from evertome.generation.domain.models import HAIKU, OPUS

from .conftest import open_book


def create(client, headers, **fields):
    body = {"name": "比べる本", "slug": "compare-a", "simulate": True, **fields}
    return client.post("/api/v1/books", json=body, headers=headers)


def test_create_an_experiment_book_with_a_lineup(client, headers, library):
    response = create(client, headers, experiment=True, model_lineup="writers-haiku")
    assert response.status_code == 201, response.text
    book = response.json()["book"]
    assert (book["experiment"], book["model_lineup"]) == (True, "writers-haiku")
    meta = read_json(library.books_dir / book["id"] / "book.json")
    assert (meta["experiment"], meta["model_lineup"]) == (True, "writers-haiku")
    listed = client.get(f"/api/v1/books/{book['id']}").json()["book"]
    assert listed["model_lineup"] == "writers-haiku"


def test_a_production_book_cannot_pick_a_lineup(client, headers):
    response = create(client, headers, model_lineup="writers-haiku")
    assert response.status_code == 422, response.text


def test_an_unknown_lineup_is_refused(client, headers):
    response = create(client, headers, experiment=True, model_lineup="writers-gpt")
    assert response.status_code == 422, response.text


def test_a_plain_book_is_production(client, headers):
    book = create(client, headers).json()["book"]
    assert (book["experiment"], book["model_lineup"]) == (False, "production")


def test_the_lineup_is_not_a_setting_you_can_change(client, headers):
    book_id = create(client, headers, experiment=True, model_lineup="writers-haiku").json()["book"][
        "id"
    ]
    url = f"/api/v1/books/{book_id}/settings"
    etag = client.get(f"/api/v1/books/{book_id}").headers["ETag"]
    response = client.patch(
        url, json={"model_lineup": "writers-opus"}, headers={**headers, "If-Match": etag}
    )
    assert response.status_code == 422, response.text  # 知らない項目は受け付けない
    assert client.get(f"/api/v1/books/{book_id}").json()["book"]["model_lineup"] == "writers-haiku"


def test_the_roles_of_an_experiment_book_use_its_lineup(client, headers, library):
    book_id = create(client, headers, experiment=True, model_lineup="writers-haiku").json()["book"][
        "id"
    ]
    book = library.get(book_id)
    registry = build_registry(open_book(book.root))
    assert registry.roles["writer"].model == HAIKU
    assert registry.roles["planner_outline"].model == HAIKU
    assert registry.roles["finisher"].model == HAIKU
    assert registry.roles["content_reviewer"].model == OPUS


def test_the_api_names_the_same_lineups_as_the_domain():
    from typing import get_args

    from evertome.entrypoints.api.schemas.books import ModelLineupName
    from evertome.generation.domain.models import LINEUPS

    assert list(get_args(ModelLineupName)) == list(LINEUPS)
