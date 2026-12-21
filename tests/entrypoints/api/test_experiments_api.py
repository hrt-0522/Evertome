"""問題のセットから、組み合わせごとに実験の本を作る（#523）。"""

from evertome.common.files import read_json


def start(client, headers, **fields):
    body = {
        "problem_set": "git-basics@1",
        "lineups": ["writers-opus", "writers-haiku"],
        "copies": 2,
        "simulate": True,
        "start": False,
        **fields,
    }
    return client.post("/api/v1/experiments", json=body, headers=headers)


def test_problem_sets_are_listed(client):
    response = client.get("/api/v1/problem-sets")
    assert response.status_code == 200, response.text
    refs = [item["ref"] for item in response.json()["items"]]
    assert "git-basics@1" in refs


def test_an_experiment_makes_books_per_lineup_and_copy(client, headers, library):
    response = start(client, headers)
    assert response.status_code == 201, response.text
    books = response.json()["books"]
    assert [book["id"] for book in books] == [
        "x-git-basics-v1-writers-opus-1",
        "x-git-basics-v1-writers-opus-2",
        "x-git-basics-v1-writers-haiku-1",
        "x-git-basics-v1-writers-haiku-2",
    ]
    for book in books:
        assert book["experiment"] is True
        assert book["problem_set"] == "git-basics@1"
        meta = read_json(library.books_dir / book["id"] / "book.json")
        assert meta["problem_set"] == "git-basics@1"
        assert meta["model_lineup"] in ("writers-opus", "writers-haiku")
        # 要件書は問題のセットのものがそのまま確定している（会話はしない）
        intake = client.get(f"/api/v1/books/{book['id']}/intake").json()
        assert intake["versions"][-1]["number"] == 1
    assert response.json()["problem_set"]["digest"]


def test_the_same_experiment_twice_is_refused_without_making_anything(client, headers, library):
    assert start(client, headers).status_code == 201
    before = sorted(path.name for path in library.books_dir.iterdir())
    again = start(client, headers, lineups=["writers-sonnet", "writers-opus"])
    assert again.status_code == 409, again.text
    assert sorted(path.name for path in library.books_dir.iterdir()) == before


def test_an_unknown_problem_set_is_refused(client, headers):
    response = start(client, headers, problem_set="no-such-set@1")
    assert response.status_code == 404, response.text


def test_copies_and_lineups_are_bounded(client, headers):
    assert start(client, headers, copies=0).status_code == 422
    assert start(client, headers, copies=4).status_code == 422
    assert start(client, headers, lineups=[]).status_code == 422
    assert start(client, headers, lineups=["writers-gpt"]).status_code == 422


def test_custom_snapshot(client, headers, library, monkeypatch):
    from evertome.generation.domain.models import Candidate

    async def catalog():
        return (
            Candidate("codex", "test", "verified", roles=("content_reviewer",), efforts=("high",)),
        ), {}

    monkeypatch.setattr(client.app.state.api, "discover", catalog)
    assert client.get("/api/v1/experiment-models").json()["candidates"][0]["model_id"] == "verified"
    choice = {
        "provider": "codex",
        "family": "test",
        "policy": "fixed",
        "version": "verified",
        "effort": "high",
    }
    bad = start(client, headers, overrides={"planner": choice})
    assert bad.status_code == 400 and "planner" in bad.text
    assert not library.books()
    response = start(client, headers, overrides={"content_reviewer": choice})
    assert response.status_code == 201, response.text
    book = response.json()["books"][0]
    assert book["role_models"]["content_reviewer"]["choice"] == choice
    assert book["role_models"]["content_reviewer"]["version"] is None
    saved = client.get("/api/v1/books").json()["items"]
    assert len(saved) == 4 and saved[0]["book"]["role_models"] == book["role_models"]


def test_codex_list_hides_unavailable_and_private_fields(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from unittest.mock import create_autospec

    from openai_codex.async_client import AsyncCodexClient
    from openai_codex.types import ModelListResponse

    from evertome.entrypoints import model_catalog

    server = create_autospec(AsyncCodexClient, instance=True)
    row = dict(
        id="private",
        model="available",
        displayName="Visible",
        description="",
        defaultReasoningEffort="medium",
        isDefault=False,
        hidden=False,
        supportedReasoningEfforts=[dict(reasoningEffort="medium", description="")],
    )
    server.model_list.return_value = ModelListResponse.model_validate(
        {
            "data": [dict(row, hidden=True), dict(row, inputModalities=["image"])],
            "nextCursor": "two",
        }
    )
    server.request.return_value = ModelListResponse.model_validate({"data": [row]})

    @asynccontextmanager
    async def connect():
        yield server

    monkeypatch.setattr(model_catalog, "connect", connect)
    result = asyncio.run(model_catalog.codex_models())
    assert len(result) == 1 and result[0].efforts == ("medium",)
    assert "private" not in repr(result)
    assert server.request.call_args.args[1]["cursor"] == "two"


def test_claude_oauth_catalog_pages(monkeypatch):
    import asyncio

    import httpx2
    from anthropic import DefaultAsyncHttpxClient

    from evertome.entrypoints import model_catalog

    def page(request):
        assert request.url.host == "api.anthropic.com"
        assert request.headers["authorization"] == "Bearer dedicated"
        assert request.headers["anthropic-beta"] == "oauth-2025-04-20"
        assert "x-api-key" not in request.headers
        first = "after_id" not in request.url.params
        if not first:
            assert request.url.params["after_id"] == "exact-1"
        n = 1 if first else 2
        item = dict(
            type="model",
            id=f"exact-{n}",
            display_name="Claude Opus",
            lifecycle="active",
            created_at=f"2026-01-0{n}T00:00:00Z",
        )
        return httpx2.Response(200, json=dict(data=[item], last_id=item["id"], has_more=first))

    monkeypatch.setenv("ANTHROPIC_API_KEY", "personal")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://invalid.example")
    monkeypatch.setattr(model_catalog.AppLogin, "token", lambda self: "dedicated")
    monkeypatch.setattr(
        model_catalog,
        "DefaultAsyncHttpxClient",
        lambda **kw: DefaultAsyncHttpxClient(transport=httpx2.MockTransport(page), **kw),
    )
    rows = asyncio.run(model_catalog.claude_models())
    assert [(r.model_id, r.latest) for r in rows] == [("exact-1", False), ("exact-2", True)]
