"""公開に出ている本を、あとから機械の採点役で採点する（#343）。"""

import json

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from evertome.contracts.evaluation import EVENT_NAME, EvaluatorKind
from evertome.delivery.adapters.release_store import JsonlDeploymentLedger
from evertome.delivery.domain.deployments import (
    Deployment,
    DeploymentAction,
    DeploymentStatus,
)
from evertome.delivery.domain.publishing import PublishTarget
from evertome.entrypoints.api.app import create_app
from evertome.entrypoints.api.security import RequestGuard
from evertome.entrypoints.bootstrap import (
    make_delivery,
    make_login,
    make_supervisor,
    open_book,
)
from evertome.entrypoints.evaluating import Evaluations, evaluate_published_book
from evertome.evaluation.adapters.run_store import JsonlRunStore
from evertome.evaluation.adapters.telemetry import OpenTelemetrySink
from evertome.generation.adapters.versioning.git_versioning import GitBookVersioning
from evertome.generation.domain.layout import BookPaths
from evertome.generation.domain.models import PRODUCTION
from evertome.generation.domain.ports import DialogReply, DialogRequest

from .conftest import AUTH, fake_access, wait_for_job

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
    progress = {
        "design_version": "v001",
        "chapters": [
            {"id": "ch01", "title": "一", "part_id": "p1", "plan_digest": "x", "status": "passed"},
            {
                "id": "ch02",
                "title": "二",
                "part_id": "p1",
                "plan_digest": "x",
                "status": "needs_human",
            },
        ],
    }
    write(book.root, "write/progress.json", json.dumps(progress))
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


def test_publish_conditions_show_the_preview_version(client, library):
    book, version = published_book(library, PublishTarget.PREVIEW)
    response = client.get(f"/api/v1/books/{book.id}/publish-conditions")
    assert response.status_code == 200, response.text
    preview = response.json()["preview"]
    assert preview["book_version"] == version
    progress = preview["progress"]
    assert (progress["passed"], progress["set_aside"], progress["finished"]) == (
        ["ch01"],
        ["ch02"],
        False,
    )
    assert [(item["name"], item["passed"], item["graded"]) for item in preview["criteria"]] == [
        ("citation_density", 1, 1),
        ("section_structure", 1, 1),
        ("sentence_length", 1, 1),
    ]


def test_publish_conditions_are_empty_before_a_preview(client, library):
    book, _ = published_book(library, PublishTarget.PRODUCTION)
    response = client.get(f"/api/v1/books/{book.id}/publish-conditions")
    assert response.json() == {"preview": None}


# ---- LLM の採点役（#346） ----

LLM_ANSWER = {
    name: {"label": "pass", "score": 0.8, "explanation": "根拠"}
    for name in ("accuracy", "clarity", "flow")
}


class FakeDialog:
    """アプリのログインで動く Claude の代わり（利用枠を使わない）。"""

    def __init__(self) -> None:
        self.requests: list[DialogRequest] = []
        self.prompts: list[str] = []

    async def __call__(self, prompt: str, request: DialogRequest, log_path) -> DialogReply:
        self.requests.append(request)
        self.prompts.append(prompt)
        return DialogReply(status="ok", structured_output=LLM_ANSWER)


@pytest.fixture
def dialog() -> FakeDialog:
    return FakeDialog()


@pytest.fixture
def llm_client(library, backup, dialog) -> TestClient:
    root = library.books_dir / ".evaluations"
    app = create_app(
        library,
        make_supervisor(library),
        RequestGuard(8765, extra_hosts=("testserver",)),
        poll_seconds=0.05,
        supervise=False,
        open_book=open_book,
        delivery=make_delivery(library.books_dir),
        agent_login=make_login(),
        backup_repositories=backup,
        evaluations=Evaluations(store=JsonlRunStore(root), logs_dir=root / "logs", dialog=dialog),
        **fake_access(library.books_dir),
    )
    return TestClient(app, headers=AUTH)


def test_the_llm_grades_once_per_chapter_and_the_run_is_kept(llm_client, headers, library, dialog):
    book, version = published_book(library)
    with llm_client:
        response = llm_client.post(
            f"/api/v1/books/{book.id}:evaluate-with-llm", json={}, headers=headers
        )
        assert response.status_code == 202, response.text
        assert response.json()["kind"] == "llm_evaluation"
        job = wait_for_job(llm_client, response.headers["Location"])
        assert job["state"] == "succeeded", job
        assert job["result_url"].endswith(f"/books/{book.id}/evaluations")

        evaluations = llm_client.get(f"/api/v1/books/{book.id}/evaluations").json()
    assert (evaluations["llm_available"], evaluations["llm_running"]) == (True, False)
    (run,) = evaluations["runs"]
    assert (run["rubric"], run["book_version"]) == ("本文の LLM の物差し", version)
    assert {(s["chapter_id"], s["name"], s["score_value"]) for s in run["scores"]} == {
        ("ch01", "accuracy", 0.8),
        ("ch01", "clarity", 0.8),
        ("ch01", "flow", 0.8),
    }
    # 原稿のある章 1 つにつき 1 回。道具は使わせない。モデルは役ごとの表から（Opus）
    (request,) = dialog.requests
    assert request.allowed_tools == [] and request.model == PRODUCTION["external_grader"]


def test_machine_runs_are_kept_too(client, headers, library):
    book, _ = published_book(library)
    client.post(f"/api/v1/books/{book.id}:evaluate", json={}, headers=headers)
    evaluations = client.get(f"/api/v1/books/{book.id}/evaluations").json()
    assert [run["rubric"] for run in evaluations["runs"]] == ["本文の機械の物差し"]
    assert evaluations["llm_available"] is False


def test_llm_grading_needs_a_connected_claude_and_a_published_book(
    client, llm_client, headers, library
):
    book, _ = published_book(library)
    unavailable = client.post(
        f"/api/v1/books/{book.id}:evaluate-with-llm", json={}, headers=headers
    )
    assert unavailable.status_code == 503
    assert unavailable.json()["code"] == "llm_unavailable"
    nothing = llm_client.post(
        f"/api/v1/books/{book.id}:evaluate-with-llm", json={"target": "preview"}, headers=headers
    )
    assert nothing.status_code == 400
    assert nothing.json()["code"] == "nothing_published"


def test_score_trend_lists_each_run_and_criterion(client, headers, library):
    book, _ = published_book(library)
    client.post(f"/api/v1/books/{book.id}:evaluate", json={}, headers=headers)
    response = client.get(f"/api/v1/books/{book.id}/evaluations/trend")
    assert response.status_code == 200
    points = response.json()["points"]
    assert points and {point["rubric"] for point in points} == {"本文の機械の物差し"}
    assert all(point["chapters"] >= point["scored"] >= point["passed"] for point in points)
