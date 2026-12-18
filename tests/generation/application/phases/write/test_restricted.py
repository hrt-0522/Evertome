import pytest

from evertome.entrypoints.bootstrap import book_app, make_runner, open_book
from evertome.generation.adapters.source_rag import Index
from evertome.generation.application.app import WRITE_GRAPH
from evertome.generation.domain.sources import Policy, Route


@pytest.mark.parametrize("answer", [True, False])
async def test_limited(book, run_plan, monkeypatch, answer):
    from evertome.generation.adapters import source_access

    monkeypatch.setattr(source_access, "web", lambda *_: pytest.fail("web"))
    monkeypatch.setattr(source_access, "read", lambda *_: pytest.fail("mcp"))
    db = book.parent / "index.sqlite"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    index = Index(db, "reader")
    index.put("manual", "rules", "v2", ["reader"], ["全体像は三段階。" if answer else "別資料"])
    index.put("manual", "private", "v1", ["else"], ["全体像は秘密。"])
    services = open_book(book)
    services.meta.update(name="本", simulate=True)
    await run_plan(book)
    services.meta.update(sources=Policy(routes=(Route(kind="rag", target="manual"),)))
    runner = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
    result = await runner.start(WRITE_GRAPH, {})
    assert result.status == "completed"
    text = services.paths.draft_path("ch01").read_text()
    assert ("全体像は三段階。" in text) == answer
    assert "秘密" not in text
    assert services.progress.progress().chapters[0].status == (
        "passed" if answer else "needs_human"
    )
    review = services.chapter_rounds.latest_round_file("ch01", "citations")
    assert review["passed"] == answer
    assert "SIM-REF" not in str(review)
    assert "example.com" not in services.paths.references_path("ch01").read_text()


@pytest.mark.parametrize("kinds", ["web", "mcp", "rag mcp", "web rag", "web rag mcp"])
async def test_mixed(book, run_plan, monkeypatch, kinds):
    from evertome.generation.adapters import source_access, source_mcp, source_web

    db = book.parent / "db"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    Index(db, "reader").put("training", "top", "1", ["reader"], ["全体像は10日"])
    uri = "manual://hr/policy"
    monkeypatch.setenv(
        "EVERTOME_MCP_SERVERS",
        '{"hr":{"endpoint":"https://test.example.org/mcp","uris":["manual://hr/policy"]}}',
    )
    calls = []

    def get(url):
        assert url == "https://docs.example.org/"
        calls.append("web")
        return 200, "", '<p>全体像は20日</p><a href="https://bad.example/">別</a>'

    def rpc(method, params):
        assert method == "resources/read" and params == {"uri": uri}
        calls.append("mcp")
        return {
            "contents": [{"uri": uri, "text": "全体像は30日"}, {"uri": uri + "x", "text": "秘密"}]
        }

    monkeypatch.setattr(source_access, "web", lambda r, q: source_web.web(r, q, get))
    monkeypatch.setattr(source_access, "read", lambda r, q, s: source_mcp.read(r, q, s, rpc))
    routes = {
        "web": Route(kind="web", target="docs.example.org", mode="host"),
        "mcp": Route(kind="mcp", target="hr", uri=uri),
        "rag": Route(kind="rag", target="training"),
    }
    services = open_book(book)
    services.meta.update(
        name="限定", simulate=True, sources=Policy(routes=tuple(routes[k] for k in kinds.split()))
    )
    await run_plan(book)
    runner = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
    assert (await runner.start(WRITE_GRAPH, {})).status == "completed"
    body = services.paths.draft_path("ch01").read_text()
    for k, n in (("web", 20), ("mcp", 30), ("rag", 10)):
        assert (f"{n}日" in body) == (k in kinds)
    assert "秘密" not in body and "bad.example" not in body
    assert set(calls) == set(kinds.split()) - {"rag"}
    review = services.chapter_rounds.latest_round_file("ch01", "citations")
    assert review["passed"] == (" " not in kinds)
    assert bool(services.link_visits.visits()) == ("web" in kinds)


async def test_resume_restrict(book, run_plan, monkeypatch):
    from evertome.generation.adapters import source_access

    monkeypatch.setattr(source_access, "web", lambda *_: pytest.fail("web"))
    services = open_book(book)
    services.meta.update(name="限定", simulate=True, sources=Policy())
    await run_plan(book)
    runner = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
    services.paths.stop_file.touch()
    result = await runner.start(WRITE_GRAPH, {})
    assert result.status == "stopped"
    services.paths.stop_file.unlink(missing_ok=True)
    services.meta.update(sources=Policy(routes=(Route(kind="web", target="docs.example.org"),)))
    resumed = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
    assert (await resumed.resume(result.run_id)).status == "completed"
    assert services.progress.progress().chapters[0].status == "needs_human"


async def test_changed_permission_and_tamper(book, run_plan, monkeypatch):
    from evertome.entrypoints.source_runtime import SourceRun

    db = book.parent / "db"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    index = Index(db, "reader")
    index.put("manual", "top", "1", ["reader"], ["全体像は三段階"])
    services = open_book(book)
    services.meta.update(
        name="限定", simulate=True, sources=Policy(routes=(Route(kind="rag", target="manual"),))
    )
    await run_plan(book)

    async def run():
        runner = make_runner(book_app(book, WRITE_GRAPH), simulate=True, simulate_step=0)
        assert (await runner.start(WRITE_GRAPH, {})).status == "completed"

    await run()
    sources = SourceRun(services, None)
    assert not sources.problem("ch01")
    draft = services.paths.draft_path("ch01")
    original = draft.read_text()
    draft.write_text(original.replace("三段階", "九段階"))
    assert sources.problem("ch01")
    draft.write_text(original)
    index.put("manual", "top", "1", [], ["全体像は三段階"])
    index.put("manual", "visible", "1", ["reader"], ["対象外"])
    await run()
    assert services.progress.progress().chapters[0].status == "needs_human"
    assert "三段階" not in draft.read_text()


async def test_restricted_dialog_ignores_handoff(book, monkeypatch):
    from evertome.entrypoints import source_runtime
    from evertome.generation.domain.ports import DialogReply, DialogRequest

    services = open_book(book)
    services.meta.update(name="test", sources=Policy())

    async def safe(prompt, *args):
        assert "引き継ぎ秘密" not in prompt and "今の質問" in prompt
        return DialogReply(status="ok", structured_output={})

    monkeypatch.setattr(source_runtime, "isolated", safe)
    request = DialogRequest(
        "旧指示", ["WebSearch", "Bash"], "claude-test", 5, book, {}, source_question="今の質問"
    )
    reply = await services.dialog("引き継ぎ秘密", request, book / "log")
    assert reply.status == "ok"


def test_no_codex_dispatch(book):
    from evertome.common.files import write_json_atomic
    from evertome.generation.domain.layout import BookPaths

    write_json_atomic(
        BookPaths(book).meta_path,
        {
            "name": "限定",
            "sources": {},
            "experiment": True,
            "model_snapshot": {
                "pairs": [],
                "overrides": [
                    [
                        "writer",
                        {
                            "choice": {"provider": "codex", "family": "gpt"},
                            "model_id": "gpt",
                            "version": None,
                        },
                    ]
                ],
            },
        },
    )
    with pytest.raises(ValueError, match="Codex"):
        make_runner(book_app(book))


async def test_real_executor_retry_without_external_connection(book, run_plan, monkeypatch):
    from dataclasses import replace
    from types import SimpleNamespace

    from evertome.entrypoints import source_runtime
    from evertome.generation.adapters import source_access
    from evertome.generation.adapters.claude.executor import AgentNodeExecutor

    db = book.parent / "mock.sqlite"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    index = Index(db, "reader")
    index.put("manual", "top", "1", ["reader"], ["全体像は三段階"])
    index.put("manual", "other", "1", ["reader"], ["別の資料"])
    services = open_book(book)
    services.meta.update(
        name="本", simulate=True, sources=Policy(routes=(Route(kind="rag", target="manual"),))
    )
    await run_plan(book)
    prompts = []

    async def isolated(prompt, *args):
        prompts.append(prompt)
        if len(prompts) == 1:
            index.delete("manual", "top")
            return SimpleNamespace(status="unavailable", limit_resets_at=None, limit_type=None)
        return SimpleNamespace(status="ok", structured_output={"scope": "章", "errors": []})

    monkeypatch.setattr(source_runtime, "isolated", isolated)
    monkeypatch.setattr(source_access, "web", lambda *_: pytest.fail("web"))
    monkeypatch.setattr(AgentNodeExecutor, "__call__", lambda *_: pytest.fail("legacy"))
    app = book_app(book, WRITE_GRAPH)
    settings = replace(
        app.settings, wait=replace(app.settings.wait, unknown_wait_seconds=0, margin_seconds=0)
    )
    runner = make_runner(replace(app, settings=settings), simulate=False)
    assert (await runner.start(WRITE_GRAPH, {})).status == "completed"
    assert "三段階" in prompts[0]
    assert all("三段階" not in prompt for prompt in prompts[1:])
    assert services.progress.progress().chapters[0].status == "needs_human"


async def test_production_roles_require_citation_approval(book, run_plan, monkeypatch):
    from types import SimpleNamespace

    from evertome.entrypoints import source_runtime

    db = book.parent / "manual.db"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    Index(db, "reader").put("manual", "top", "1", ["reader"], ["全体像は三段階"])
    services = open_book(book)
    services.meta.update(
        name="本", simulate=True, sources=Policy(routes=(Route(kind="rag", target="manual"),))
    )
    await run_plan(book)
    titles = []

    async def isolated(prompt, model, schema, folder):
        titles.append(schema["title"])
        if schema["title"] == "SourceWriting":
            assert "全体像は三段階" in prompt
            output = {"supported": True}
        elif schema["title"] == "CitationReview":
            output = {"scope": "章", "errors": [], "checked_sources": []}
        else:
            output = {"scope": "章", "errors": []}
        return SimpleNamespace(status="ok", structured_output=output)

    monkeypatch.setattr(source_runtime, "isolated", isolated)
    runner = make_runner(book_app(book, WRITE_GRAPH), simulate=False)
    assert (await runner.start(WRITE_GRAPH, {})).status == "completed"
    assert {"SourceWriting", "CitationReview", "ContentReview"} <= set(titles)
    assert services.progress.progress().chapters[0].status == "needs_human"


async def test_finish_revise_and_live_removal(book, run_plan, monkeypatch):
    from evertome.entrypoints.source_runtime import SourceRun
    from evertome.generation.adapters import source_access
    from evertome.generation.application.app import FINISH_GRAPH, REVISE_GRAPH

    db = book.parent / "mock.sqlite"
    monkeypatch.setenv("EVERTOME_RAG_DB", str(db))
    monkeypatch.setenv("EVERTOME_RAG_READER", "reader")
    index = Index(db, "reader")
    index.put("manual", "top", "1", ["reader"], ["全体像は三段階"])
    services = open_book(book)
    route = Route(kind="rag", target="manual")
    services.meta.update(name="本", simulate=True, sources=Policy(routes=(route,)))
    monkeypatch.setattr(source_access, "web", lambda *_: pytest.fail("web"))
    monkeypatch.setattr(source_access, "read", lambda *_: pytest.fail("mcp"))
    await run_plan(book)
    for graph in (WRITE_GRAPH, FINISH_GRAPH, REVISE_GRAPH):
        runner = make_runner(book_app(book, graph), simulate=True, simulate_step=0)
        assert (await runner.start(graph, {})).status == "completed"
    running = SourceRun(services, None)
    services.meta.update(sources=Policy())
    monkeypatch.setattr(source_access, "fetch", lambda *_: pytest.fail("revoked"))
    assert running.evidence("ch01", "writer") == ([], "許可外")
    assert "三段階" not in (services.paths.research_dir / "sources.jsonl").read_text()


def test_no_provider_fallback_in_simulation(book):
    from dataclasses import replace

    open_book(book).meta.update(name="限定", sources=Policy())
    with pytest.raises(ValueError, match="模擬応答"):
        make_runner(replace(book_app(book), simulation_responder=None), simulate=True)
