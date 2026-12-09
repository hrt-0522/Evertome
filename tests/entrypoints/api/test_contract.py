"""API が約束（api/openapi.json）どおりに答えるかを、Schemathesis で外から叩いて確かめる（#144）。

型を付けた操作に、約束から作った要求（境目の値・おかしな値を含む）を送り、
- 5xx にならない
- 答えの状態の番号が約束に載っている
- 答えの中身が約束の型と合う（失敗は Problem Details）
を確かめる。型を付けていない操作（api/spectral.json の overrides）は、型を付けた Issue で加える。

本を動かす操作（loop:start・loop:restart）はループのプロセスを起こすので、ここでは送らない
（tests/entrypoints/api/test_app.py の流れのテストで確かめる）。
実行の変化を流し続ける stream は、切れるまで答えが終わらないので送らない
（tests/entrypoints/api/test_runs_api.py で確かめる）。
"""

import json
from pathlib import Path

import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from support import FakeAgent

from textbook_creator.entrypoints.api.version import API_PREFIX
from textbook_creator.workflow.model import NodeResult
from textbook_creator.workflow.runtime import Runner, RunnerSettings

from .conftest import TOKEN

REPOSITORY = Path(__file__).resolve().parents[3]
BOOK_ID = "contract-book"
HEADERS = {
    "X-Textbook-Token": TOKEN,
    "Origin": "http://127.0.0.1:8765",
    "Host": "testserver",
}
# 送らない操作（理由は上の説明）
NOT_SENT = {"start_loop", "restart_loop", "stream"}


def typed_operation_ids() -> list[str]:
    """型を付けた操作（overrides に載っていないもの）の operation_id。"""
    document = json.loads((REPOSITORY / "api" / "openapi.json").read_text(encoding="utf-8"))
    ruleset = json.loads((REPOSITORY / "api" / "spectral.json").read_text(encoding="utf-8"))
    untyped = set()
    for override in ruleset.get("overrides", []):
        for pointer in override["files"]:
            fragment = pointer.split("#/paths/", 1)[1]
            escaped_path, method = fragment.rsplit("/", 1)
            path = escaped_path.replace("%7B", "{").replace("%7D", "}").replace("~1", "/")
            untyped.add((path, method))
    return sorted(
        operation["operationId"]
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if (path, method) not in untyped and operation["operationId"] not in NOT_SENT
    )


@pytest.fixture
async def finished_run(library, registry) -> str:
    """約束を試す本に、終わった実行を 1 つ置く（実行を読む操作の答えも確かめるため）。"""
    book = library.create("約束を試す本", simulate=True, book_id=BOOK_ID)
    agent = FakeAgent(
        {"writer": [NodeResult("done", attributes={"gen_ai.usage.input_tokens": 1})] * 2}
    )
    settings = RunnerSettings(runs_dir=book.root / "runs", trace_context_keys=("chapter_id",))
    report = await Runner(registry, book.root, settings, agent_executor=agent).start("book")
    return report.run_id


@pytest.fixture
def api_schema(client, finished_run):
    loaded = schemathesis.openapi.from_asgi(f"{API_PREFIX}/openapi.json", client.app)
    return loaded


ONLY = "^(" + "|".join(typed_operation_ids()) + ")$"
schema = schemathesis.pytest.from_fixture("api_schema").include(operation_id_regex=ONLY)


@schema.parametrize()
@settings(
    max_examples=25,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
def test_typed_operations_keep_the_contract(case, client, finished_run):
    if "book_id" in (case.path_parameters or {}):
        case.path_parameters["book_id"] = BOOK_ID  # 本を引けたあとの答えも確かめる
    if "run_id" in (case.path_parameters or {}):
        case.path_parameters["run_id"] = finished_run  # 実行を引けたあとの答えも確かめる
    if case.headers and "If-Match" in case.headers:
        # etag を付けた要求は、今の etag に差し替える
        # （付けない要求は、そのまま送って断られるかを見る。
        # 古い etag で断る 412 は test_book_settings_api.py で確かめる）
        current = client.get(case.formatted_path).headers.get("ETag", '"none"')
        case.headers["If-Match"] = current
    case.call_and_validate(headers=HEADERS)
