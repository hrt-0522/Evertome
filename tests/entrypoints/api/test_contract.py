"""API が約束（api/openapi.json）どおりに答えるかを、Schemathesis で外から叩いて確かめる（#144）。

型を付けた操作に、約束から作った要求（境目の値・おかしな値を含む）を送り、
- 5xx にならない
- 答えの状態の番号が約束に載っている
- 答えの中身が約束の型と合う（失敗は Problem Details）
を確かめる。型を付けていない操作（api/spectral.json の overrides）は、型を付けた Issue で加える。

本を動かす操作（loop:start・loop:restart）はループのプロセスを起こすので、ここでは送らない
（tests/entrypoints/api/test_app.py の流れのテストで確かめる）。
変化のイベント（/events）は JSON で読む口だけを叩く。SSE で流す口は切れるまで答えが終わらない
ので、tests/entrypoints/api/test_events_api.py で確かめる。

外に出る操作は、送っても外に出ない形にしてから叩く（#148）：
- git（控えを送る・公開）は GIT_ALLOW_PROTOCOL=file で手元のファイルの先だけにする。
  作り出した URL が https:// でも、git はつなぎに行かずに失敗する（失敗は答えの中か 502）
- 控えのリポジトリを作るのは、手元の bare リポジトリの偽物（conftest.py の backup）
- ログインを確かめる（agent-login:verify）は、モデルに問い合わせない偽物にする
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import schemathesis
from book_fixtures import REQUIREMENTS, write_two_chapter_book
from hypothesis import HealthCheck, settings
from support import FakeAgent

from textbook_creator.adapters.claude.login import AppLogin
from textbook_creator.domain.agent_login import LoginStatus
from textbook_creator.domain.jobs import Job
from textbook_creator.entrypoints.api.version import API_PREFIX
from textbook_creator.entrypoints.bootstrap import open_book
from textbook_creator.workflow.model import NodeResult
from textbook_creator.workflow.runtime import Runner, RunnerSettings

from .conftest import TOKEN

REPOSITORY = Path(__file__).resolve().parents[3]
BOOK_ID = "contract-book"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Origin": "http://127.0.0.1:8765",
    "Host": "testserver",
}
# 送らない操作（理由は上の説明）
NOT_SENT = {"start_loop", "restart_loop"}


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


def etag_source(path: str) -> str:
    """If-Match に入れる印を読む場所。要件書の下書きと確定は、要件定義の状態の印。"""
    if "/intake" in path:
        return path.split("/intake", 1)[0] + "/intake"
    return path.split(":", 1)[0]


class OfflineLogin(AppLogin):
    """確かめるときにモデルへ問い合わせない（利用枠を使わない）ログイン。"""

    async def verify(self) -> LoginStatus:
        data = self.read()
        if data:
            data["check"] = {"at": datetime.now(UTC).isoformat(), "ok": True, "message": "試験"}
            self.write(data)
        return self.status()


@pytest.fixture
def api_schema(client, library, monkeypatch, tmp_path):
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    client.app.state.api.login = OfflineLogin()
    book = library.create("約束を試す本", simulate=True, book_id=BOOK_ID)
    # 答えの中身を空でなくする：設計書・確定したバージョン・資料・選び終えた変更の見積もり。
    # 下書きは空のままにして、確定（intake:commit）が計画のループを起こさないようにする
    write_two_chapter_book(book.root)  # 設計書はバージョン 1 から作った
    services = open_book(book.root)
    services.intake.commit(REQUIREMENTS)
    services.intake.commit({**REQUIREMENTS, "volume": "5 部 15 章"})
    client.put(
        f"{API_PREFIX}/books/{BOOK_ID}/intake/resources/notes.md",
        content="# メモ".encode(),
        headers=HEADERS,
    )
    # 仕事の記録（読む・一覧・取り消しの答えを確かめる。終わった仕事なので取り消しは 409）
    services.jobs.save(
        Job("job-0000000000000001-00000000", "intake_turn", "succeeded", "2026-12-10T00:00:00")
    )
    changes = book.paths.requirements_dir / "changes"
    changes.mkdir(parents=True, exist_ok=True)
    (changes / "v002.json").write_text(
        json.dumps(
            {
                "version": 2,
                "previous": 1,
                "status": "assessed",
                "started_at": "2026-12-09T00:00:00+09:00",
                "decision": "whole",  # 選び終えているので、:decide はループを起こさずに断る
                "scope": "partial",
                "reason": "章が増えた",
                "rewrite": [{"chapter_id": "ch01", "reason": "前提が変わった"}],
                "new_chapters": [],
                "other": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    loaded = schemathesis.openapi.from_asgi(f"{API_PREFIX}/openapi.json", client.app)
    return loaded


@pytest.fixture
async def finished_run(api_schema, library, registry) -> str:
    """約束を試す本に、終わった実行を 1 つ置く（実行を読む操作の答えも確かめるため）。"""
    book = library.get(BOOK_ID)
    agent = FakeAgent(
        {"writer": [NodeResult("done", attributes={"gen_ai.usage.input_tokens": 1})] * 2}
    )
    settings = RunnerSettings(runs_dir=book.root / "runs", trace_context_keys=("chapter_id",))
    report = await Runner(registry, book.root, settings, agent_executor=agent).start("book")
    return report.run_id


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
        current = client.get(etag_source(case.formatted_path)).headers.get("ETag", '"none"')
        case.headers["If-Match"] = current
    case.call_and_validate(headers=HEADERS)
