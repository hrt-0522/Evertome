"""役別モデルと教材を使う実験本でも、停止・再開をまたいで取得元を守る。"""

import json

import pytest

from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.adapters import source_access
from evertome.generation.adapters.source_rag import Index
from evertome.generation.application.app import WRITE_GRAPH
from evertome.generation.domain.models import Candidate, Choice, freeze_models
from evertome.generation.domain.sources import Policy, Route


@pytest.mark.parametrize("found", [True, False])
async def test_restricted_experiment_with_lesson(book, run_plan, monkeypatch, found):
    db = book.parent / "db"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    monkeypatch.setattr(source_access, "web", lambda *_: pytest.fail("WEB"))
    monkeypatch.setattr(source_access, "read", lambda *_: pytest.fail("MCP"))
    Index(db, "reader").put(
        "manual", "rule", "2026", ["reader"], ["全体像は三段階。" if found else "別資料"]
    )
    services = open_book(book)

    def models(provider):
        return freeze_models(
            "production",
            {"content_reviewer": Choice(provider, "example")},
            (
                Candidate(
                    provider,
                    "example",
                    provider + "-test",
                    latest=True,
                    roles=("content_reviewer",),
                ),
            ),
        )

    services.meta.update(
        name="test",
        simulate=True,
        experiment=True,
        model_snapshot=models("claude"),
        sources=Policy(routes=(Route(kind="rag", target="manual"),)),
    )
    await run_plan(book)
    path = services.paths.design_dir / "v001.json"
    design = json.loads(path.read_text())
    design["parts"][0]["chapters"][0]["sections"][0]["points"] = [
        dict(
            topic="全体像",
            goal="手順の復習",
            reason="順番を示す",
            fallback="原文",
            kinds=["svg"],
            svg=dict(labels=["確認", "更新"], description="更新の順序"),
        )
    ]
    path.write_text(json.dumps(design))
    runner = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
    assert runner.registry.roles["content_reviewer"].model == "claude-test"
    services.paths.stop_file.touch()
    stopped = await runner.start(WRITE_GRAPH, {})
    assert stopped.status == "stopped"
    services.paths.stop_file.unlink(missing_ok=True)
    services.meta.update(model_snapshot=models("codex"))
    with pytest.raises(ValueError, match="Codex"):
        await runner.resume(stopped.run_id)
    with pytest.raises(ValueError, match="Codex"):
        make_runner(book_app(book, WRITE_GRAPH))
    services.meta.update(model_snapshot=models("claude"))
    report = await runner.resume(stopped.run_id)
    assert report.status == "completed"
    assert services.chapter_rounds.latest_round_file("ch01", "citations")["passed"] == found
    assert ("全体像は三段階。" in services.paths.draft_path("ch01").read_text()) == found
    if found:
        assert "更新の順序" in services.paths.page_path("ch01").read_text()
        assert services.progress.progress().chapters[0].status == "passed"
    else:
        assert services.progress.progress().chapters[0].status == "needs_human"
