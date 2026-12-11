"""公開に出ている本を、あとから機械の採点役で採点する（#343）。"""

import json

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from textbook_creator.adapters.versioning.git_versioning import GitBookVersioning
from textbook_creator.contracts.evaluation import EVENT_NAME, EvaluatorKind
from textbook_creator.delivery.adapters.release_store import JsonlDeploymentLedger
from textbook_creator.delivery.domain.deployments import (
    Deployment,
    DeploymentAction,
    DeploymentStatus,
)
from textbook_creator.delivery.domain.publishing import PublishTarget
from textbook_creator.domain.layout import BookPaths
from textbook_creator.entrypoints.bootstrap import make_delivery
from textbook_creator.entrypoints.evaluating import evaluate_published_book
from textbook_creator.evaluations.adapters.telemetry import OpenTelemetrySink

PUBLISHED = "<h2>1.1 一</h2><p>道具を使う。{{a}}</p><h2>1.2 二</h2><p>結果を見る。{{b}}</p>"


def write(root, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def published_book(library, target=PublishTarget.PRODUCTION):
    """本を記録し、そのバージョンを公開の先に出したことにする（配布の記録に 1 行足す）。"""
    book = library.set_publish_slug(library.create("本"), "hon")
    design = {
        "outline": {
            "parts": [
                {
                    "id": "p1",
                    "chapters": [
                        {"id": "ch01", "title": "一"},
                        {"id": "ch02", "title": "まだ書いていない"},
                    ],
                }
            ]
        }
    }
    write(book.root, "design/v001.json", json.dumps(design))
    write(book.root, "manuscript/ch01/draft.html", PUBLISHED)
    entry = GitBookVersioning(BookPaths(book.root)).record("公開する", push=False)
    assert entry is not None
    JsonlDeploymentLedger(library.books_dir / ".publish").append(
        Deployment(
            id="d1",
            environment=target,
            slug="hon",
            book_id=book.id,
            release_id="r" * 64,
            book_version=entry.commit,
            action=DeploymentAction.DEPLOY,
            started_at="2026-12-11T00:00:00+00:00",
            finished_at="2026-12-11T00:00:01+00:00",
            status=DeploymentStatus.SUCCEEDED,
        )
    )
    # 公開したあとに本が書き換わっても、採点は出ているバージョンを読む
    write(book.root, "manuscript/ch01/draft.html", "<p>書きかけ</p>")
    return book, entry.commit


def test_the_published_version_is_graded_chapter_by_chapter(client, headers, library):
    book, version = published_book(library)
    response = client.post(f"/api/v1/books/{book.id}:evaluate", json={}, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["target"], body["book_version"], body["release_id"]) == (
        "production",
        version,
        "r" * 64,
    )
    assert body["rubric"] == "本文の機械の物差し"
    assert {(s["chapter_id"], s["name"], s["score_label"]) for s in body["scores"]} == {
        ("ch01", "citation_density", "pass"),
        ("ch01", "section_structure", "pass"),
        ("ch01", "sentence_length", "pass"),
    }


def test_nothing_published_is_400(client, headers, library):
    book, _ = published_book(library, PublishTarget.PRODUCTION)
    response = client.post(
        f"/api/v1/books/{book.id}:evaluate", json={"target": "preview"}, headers=headers
    )
    assert response.status_code == 400
    assert response.json()["code"] == "nothing_published"
    unnamed = library.create("名前のない本")
    response = client.post(f"/api/v1/books/{unnamed.id}:evaluate", json={}, headers=headers)
    assert response.status_code == 400


def test_results_are_evaluation_events_tied_to_the_book_version(library):
    book, version = published_book(library)
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    sink = OpenTelemetrySink(provider.get_tracer("test"))

    evaluation = evaluate_published_book(
        make_delivery(library.books_dir),
        lambda wanted: GitBookVersioning(BookPaths(book.root)) if wanted == book.id else None,
        book,
        sink=sink,
    )
    assert {result.subject.book_version for result in evaluation.results} == {version}
    assert {result.evaluator_kind for result in evaluation.results} == {EvaluatorKind.EXTERNAL}
    (span,) = exporter.get_finished_spans()
    assert span.name == "evaluate ch01"
    assert [event.name for event in span.events] == [EVENT_NAME] * 3
