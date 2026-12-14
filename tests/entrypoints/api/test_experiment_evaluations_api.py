"""実験の本を、最新の記録のバージョンで採点する（#536）。実験の本は公開しないので、公開の先は見ない。"""

import json

from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import HAIKU, OPUS

from .conftest import wait_for_job
from .test_evaluations_api import PUBLISHED, dialog, llm_client, write  # noqa: F401

SET = "git-basics@1"


def make_experiment(client, headers, lineups=("writers-opus", "writers-haiku"), copies=1):
    body = {
        "problem_set": SET,
        "lineups": list(lineups),
        "copies": copies,
        "simulate": False,
        "start": False,
    }
    response = client.post("/api/v1/experiments", json=body, headers=headers)
    assert response.status_code == 201, response.text
    return [book["id"] for book in response.json()["books"]]


def write_chapter(library, book_id: str) -> str:
    """章を 1 つ書いて記録する（ループが書いたことにする）。記録の commit を返す。"""
    root = library.books_dir / book_id
    design = {"outline": {"parts": [{"id": "p1", "chapters": [{"id": "ch01", "title": "一"}]}]}}
    write(root, "design/v001.json", json.dumps(design))
    write(root, "manuscript/ch01/draft.html", PUBLISHED)
    progress = {
        "design_version": "v001",
        "chapters": [
            {"id": "ch01", "title": "一", "part_id": "p1", "plan_digest": "x", "status": "passed"}
        ],
    }
    write(root, "write/progress.json", json.dumps(progress))
    entry = GitBookVersioning(BookPaths(root)).record("章を書いた", push=False)
    assert entry is not None
    return entry.commit


def test_an_experiment_is_graded_at_each_books_latest_version(client, headers, library):
    opus, haiku = make_experiment(client, headers)
    version = write_chapter(library, opus)
    write_chapter(library, haiku)
    response = client.post(f"/api/v1/experiments/{SET}:evaluate", json={}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["problem_set"] == SET
    graded = {item["book_id"]: item for item in body["books"]}
    assert set(graded) == {opus, haiku}
    assert graded[opus]["target"] == "experiment"
    assert graded[opus]["book_version"] == version
    assert {score["chapter_id"] for score in graded[opus]["scores"]} == {"ch01"}
    # 採点の記録にも残り、本の採点の一覧で読める
    (run,) = client.get(f"/api/v1/books/{opus}/evaluations").json()["runs"]
    assert (run["target"], run["book_version"], run["release_id"]) == ("experiment", version, "")


def test_a_single_experiment_book_is_graded_without_publishing(client, headers, library):
    (book_id,) = make_experiment(client, headers, lineups=("writers-haiku",))
    version = write_chapter(library, book_id)
    response = client.post(f"/api/v1/books/{book_id}:evaluate", json={}, headers=headers)
    assert response.status_code == 200, response.text
    assert (response.json()["target"], response.json()["book_version"]) == ("experiment", version)


def test_an_unknown_experiment_is_404(client, headers):
    response = client.post("/api/v1/experiments/no-such-set@1:evaluate", json={}, headers=headers)
    assert response.status_code == 404, response.text


def test_the_llm_grades_every_book_and_never_sees_the_writer(
    llm_client,  # noqa: F811
    headers,
    library,
    dialog,  # noqa: F811
):
    with llm_client:
        opus, haiku = make_experiment(llm_client, headers)
        write_chapter(library, opus)
        write_chapter(library, haiku)
        response = llm_client.post(
            f"/api/v1/experiments/{SET}:evaluate-with-llm", json={}, headers=headers
        )
        assert response.status_code == 202, response.text
        jobs = response.json()["jobs"]
        assert {job["book_id"] for job in jobs} == {opus, haiku}
        for job in jobs:
            done = wait_for_job(llm_client, f"/api/v1/jobs/{job['id']}")
            assert done["state"] == "succeeded", done
        runs = llm_client.get(f"/api/v1/books/{haiku}/evaluations").json()["runs"]
    assert [run["target"] for run in runs] == ["experiment"]
    # 採点役は本番の表の Opus のまま。書き手のモデルも組み合わせの名前も見せない
    assert len(dialog.requests) == 2
    for request, prompt in zip(dialog.requests, dialog.prompts, strict=True):
        assert request.model == OPUS
        shown = prompt + request.system_prompt + json.dumps(request.output_schema or {})
        for hidden in (HAIKU, "writers-haiku", "writers-opus", "haiku", "Haiku"):
            assert hidden not in shown
