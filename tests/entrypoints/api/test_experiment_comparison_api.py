"""モデルの組み合わせごとに、実験の本づくりを比べる表（#524）。"""

import json

import pytest

from evertome.contracts import telemetry as semconv
from evertome.generation.domain.models import HAIKU, OPUS
from evertome.observability.adapters.span_files import SpanFileWriter
from evertome.workflow.tracing import Tracer

from .test_experiment_evaluations_api import SET, make_experiment, write_chapter


def write_progress(library, book_id: str, chapters: list[tuple[str, int]]) -> None:
    """章ごとの（状態, 終えた試行の数）を進み具合に書く。"""
    progress = {
        "design_version": "v001",
        "chapters": [
            {
                "id": f"ch{index:02d}",
                "title": "章",
                "part_id": "p1",
                "plan_digest": "x",
                "status": status,
                "attempts": attempts,
            }
            for index, (status, attempts) in enumerate(chapters, start=1)
        ],
    }
    (library.books_dir / book_id / "write" / "progress.json").write_text(
        json.dumps(progress), encoding="utf-8"
    )


def record_agent(library, book_id: str, run_id: str, input_tokens: int, seconds: int) -> None:
    folder = library.books_dir / book_id / "runs" / run_id
    folder.mkdir(parents=True)
    tracer = Tracer(folder, run_id, sink=SpanFileWriter(folder))
    root = tracer.start_span("run", semconv.KIND_RUN, start_time="2026-12-14T00:00:00+00:00")
    agent = tracer.start_span(
        "invoke_agent writer",
        semconv.KIND_AGENT,
        parent=root,
        attributes={semconv.AGENT_NAME: "writer"},
        start_time="2026-12-14T00:00:00+00:00",
    )
    agent.set_attributes(
        {semconv.INPUT_TOKENS: input_tokens, semconv.OUTPUT_TOKENS: 100, semconv.COST_USD: 0.5}
    )
    agent.end(end_time=f"2026-12-14T00:00:{seconds:02d}+00:00")
    root.end(end_time="2026-12-14T00:01:00+00:00")


def test_the_comparison_lines_up_books_and_lineups(client, headers, library):
    opus1, opus2, haiku1, haiku2 = make_experiment(client, headers, copies=2)
    for book_id in (opus1, opus2, haiku1, haiku2):
        write_chapter(library, book_id)
    write_progress(library, opus1, [("passed", 1), ("passed", 2)])
    write_progress(library, opus2, [("passed", 1), ("passed", 1)])
    write_progress(library, haiku1, [("passed", 3), ("needs_human", 5)])
    write_progress(library, haiku2, [("passed", 2), ("todo", 0)])
    record_agent(library, opus1, "run-1", 1000, 30)
    record_agent(library, opus1, "run-2", 500, 10)
    record_agent(library, haiku1, "run-1", 4000, 20)
    assert client.post(f"/api/v1/experiments/{SET}:evaluate", headers=headers).status_code == 200

    response = client.get(f"/api/v1/experiments/{SET}/comparison")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["problem_set"] == SET
    rows = {row["book_id"]: row for row in body["books"]}
    assert rows[opus1]["model_lineup"] == "writers-opus"
    assert rows[opus1]["writing_model"] == OPUS
    assert (rows[opus1]["chapters"], rows[opus1]["passed"], rows[opus1]["first_try_passed"]) == (
        2,
        2,
        1,
    )
    assert rows[opus1]["attempts"] == 3
    assert rows[opus1]["input_tokens"] == 1500
    assert rows[opus1]["agent_seconds"] == pytest.approx(40)
    assert rows[haiku1]["set_aside"] == 1
    assert rows[opus2]["input_tokens"] == 0  # 記録がない本は 0
    # 機械の採点の項目ごとの平均（最新の採点から）
    scored = {(score["rubric"], score["name"]) for score in rows[opus1]["scores"]}
    assert ("本文の機械の物差し", "sentence_length") in scored

    lineups = {row["model_lineup"]: row for row in body["lineups"]}
    assert list(lineups) == ["writers-opus", "writers-haiku"]  # 組み合わせの表（LINEUPS）の順
    opus, haiku = lineups["writers-opus"], lineups["writers-haiku"]
    assert (opus["books"], opus["writing_model"], haiku["writing_model"]) == (2, OPUS, HAIKU)
    assert opus["passed_ratio"] == pytest.approx(1.0)  # 4 章中 4 章
    assert haiku["passed_ratio"] == pytest.approx(0.5)  # 4 章中 2 章
    assert opus["first_try_ratio"] == pytest.approx(0.75)
    assert haiku["first_try_ratio"] == pytest.approx(0.0)
    assert opus["attempts_per_passed"] == pytest.approx(5 / 4)
    assert opus["input_tokens_mean"] == pytest.approx(750)
    assert haiku["input_tokens_mean"] == pytest.approx(2000)
    assert any(score["name"] == "sentence_length" for score in opus["scores"])


def test_an_unknown_experiment_has_no_comparison(client):
    response = client.get("/api/v1/experiments/no-such-set@1/comparison")
    assert response.status_code == 404, response.text


def test_compare_snapshots_and_missing_measurements(client, headers, library, monkeypatch):
    from evertome.generation.domain.models import Candidate

    from .test_experiments_api import start

    async def catalog():
        return tuple(
            Candidate("claude", family, family + "-id", latest=True, roles=("writer",))
            for family in ("a", "b")
        ), {}

    monkeypatch.setattr(client.app.state.api, "discover", catalog)
    for family in ("a", "b"):
        response = start(
            client,
            headers,
            lineups=["production"],
            overrides={"writer": {"provider": "claude", "family": family}},
        )
        assert response.status_code == 201
        for book in response.json()["books"]:
            (library.books_dir / book["id"] / "write").mkdir(exist_ok=True)
            write_progress(library, book["id"], [("passed", 1)])
            for number in (1, 2):
                folder = library.books_dir / book["id"] / "write/rounds/ch01" / f"1-{number}"
                folder.mkdir(parents=True)
                (folder / "content.json").write_text(
                    json.dumps({"previous_error_checks": [{"fixed": False}] if number == 2 else []})
                )
    data = client.get(f"/api/v1/experiments/{SET}/comparison").json()
    assert len(data["lineups"]) == 2
    for row in data["lineups"]:
        assert row["books"] == 2 and row["different_roles"] == ["writer"]
        assert row["measurements"]["input_tokens"] is None
        assert row["measurements"]["revisions"] == 1
        assert row["measurements"]["recurrences"] == 1
        assert row["measurements"]["first_pass_ratio"] == 0
    assert all(row["measurements"]["agent_seconds"] is None for row in data["books"])


def test_grade_conditions_partition_identical_models():
    from dataclasses import replace
    from pathlib import Path

    from evertome.entrypoints.experiments import compare_book, compare_lineups
    from evertome.generation.domain.book import Book

    book = Book("one", "title", Path("."), False, "", experiment=True)
    row = compare_book(book, None, {}, [])
    assert row.measurements.input_tokens is None
    assert (
        len(compare_lineups([row, replace(row, book_id="two", evaluators={"quality": "v2"})], {}))
        == 2
    )
