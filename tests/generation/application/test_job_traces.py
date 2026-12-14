"""チャット欄と要件定義の 1 回のやり取り（仕事 1 つ）を 1 トレースにする（#376）。"""

import asyncio
import json

from evertome.contracts import telemetry as semconv
from evertome.entrypoints.bootstrap import make_job_queue, open_book
from evertome.generation.adapters.storage.library import Library
from evertome.generation.application.jobs import BOOK_ID, JOB_ID, JOB_KIND, JobBoard, Worker
from evertome.workflow.tracing import current_span


def read_spans(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def run_job(tmp_path, kind, work):
    library = Library(tmp_path)
    services = open_book(library.create("本", book_id="hon", simulate=True).root)
    queue = make_job_queue(library.books_dir)
    job = JobBoard(queue).accept(services, "hon", kind, {}, (kind,))

    async def handler(book_id, accepted):
        return await work()

    asyncio.run(Worker(queue, lambda book_id: services, {kind: handler}, worker_id="w1").drain())
    return services, job


def test_a_chat_turn_is_one_trace_with_the_book_and_job(tmp_path):
    seen = {}

    async def work():
        seen["span"] = current_span.get()

    services, job = run_job(tmp_path, "chat_turn", work)
    trace_dir = services.paths.jobs_dir / job.id
    [root] = read_spans(trace_dir / "spans.jsonl")
    assert root["name"] == "invoke_workflow chat_turn"
    assert root["status"] == "ok" and root["parent_span_id"] is None
    attributes = root["attributes"]
    assert attributes[semconv.TRACE_UNIT] == "chat_turn"
    assert attributes[JOB_ID] == job.id and attributes[JOB_KIND] == "chat_turn"
    assert attributes[BOOK_ID] == "hon"
    assert seen["span"].span_id == root["span_id"]  # 仕事の中では、頭のスパンが今のスパン
    assert current_span.get() is None


def test_a_failed_intake_turn_ends_its_trace_as_an_error(tmp_path):
    async def work():
        raise RuntimeError("壊れた")

    services, job = run_job(tmp_path, "intake_turn", work)
    [root] = read_spans(services.paths.jobs_dir / job.id / "spans.jsonl")
    assert root["status"] == "error"


def test_other_jobs_do_not_make_a_trace(tmp_path):
    async def work():
        assert current_span.get() is None

    services, job = run_job(tmp_path, "llm_evaluation", work)
    assert not (services.paths.jobs_dir / job.id).exists()
    assert services.jobs.get(job.id).state == "succeeded"


# ---- 仕事の結果の一言（#269） ----


def test_a_job_keeps_the_summary_its_work_returns(tmp_path):
    async def work():
        return "テスト公開しました"

    services, job = run_job(tmp_path, "publish", work)
    saved = services.jobs.get(job.id)
    assert saved is not None
    assert (saved.state, saved.summary) == ("succeeded", "テスト公開しました")


def test_a_job_without_a_summary_and_an_old_record_have_none(tmp_path):
    async def work():
        return None

    services, job = run_job(tmp_path, "ledger_triage", work)
    saved = services.jobs.get(job.id)
    assert saved is not None and saved.summary is None
    from evertome.generation.domain.jobs import Job

    old = {"id": job.id, "kind": "chat_turn", "state": "succeeded", "accepted_at": "t"}
    assert Job.from_json(old).summary is None
