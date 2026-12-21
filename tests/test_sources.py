import pytest

from evertome.generation.domain.book import BookMeta
from evertome.generation.domain.sources import Broker, Policy, Route


def test_sources():
    assert BookMeta().sources is None
    assert BookMeta(sources={}).sources == Policy()
    with pytest.raises(ValueError):
        BookMeta(sources={"unknown": True})
    a = Route(kind="rag", target="manual")
    b = Route(kind="rag", target="other")
    start = Policy(routes=(a,))
    calls = []
    current = Policy(routes=(a, b))
    broker = Broker(start, lambda: current, lambda r, q: calls.append(r) or [])
    assert broker.search(b, "q").status == "denied"
    assert broker.search(a, "q").status == "missing"
    current = Policy()
    assert broker.search(a, "q").status == "denied"
    assert calls == [a]


def test_resume(tmp_path):
    from evertome.generation.adapters.storage.source_snapshot import snapshot

    assert snapshot(tmp_path, Policy()) == Policy()
    assert snapshot(tmp_path, Policy(routes=(Route(kind="rag", target="x"),))) == Policy()


def test_web():
    from evertome.generation.adapters.source_web import allowed, web

    route = Route(kind="web", target="docs.example.com", mode="host")
    for host in ("api.docs.example.com", "blog.example.com", "docs.example.com.invalid"):
        assert not allowed(route, f"https://{host}/")
    assert allowed(route.model_copy(update={"mode": "subdomains"}), "https://api.docs.example.com/")
    tree = Route(kind="web", target="https://docs.example.com/guide/", mode="tree")
    assert allowed(tree, "https://DOCS.example.com:443/guide/a")
    for path in ("guide-old/", "guide/../x", "guide/%2e%2e/x", "guide//x", "guide/x?q=1"):
        assert not allowed(tree, "https://docs.example.com/" + path)
    calls = []

    def request(url):
        calls.append(url)
        return 302, "/guide/b" if len(calls) == 1 else "//bad.example.com", ""

    with pytest.raises(PermissionError):
        web(tree, "q", request)
    assert calls == [tree.target, tree.target + "b"]
    for url in (
        "http://docs.example.com/",
        "https://docs.example.com:444/",
        "https://a@docs.example.com/",
    ):
        assert not allowed(route, url)


def test_rag(tmp_path):
    from evertome.generation.adapters.source_rag import Index

    index = Index(tmp_path / "db", "reader")
    route = Route(kind="rag", target="training")
    broker = Broker(Policy(routes=(route,)), lambda: Policy(routes=(route,)), index.search)
    index.put("other", "wrong", "1", ["reader"], ["更新期限 90日"])
    index.put("training", "hidden", "1", ["admin"], ["更新期限 40日"])
    index.put("training", "guide", "1", ["reader"], ["序文", "更新期限 30日"])
    (old,) = broker.search(route, "更新期限").hits
    assert (old.document, old.location, old.quote) == ("guide", "2.1", "更新期限 30日")
    assert broker.search(route, "費用").status == "missing"
    index.put("training", "guide", "2", ["reader"], ["更新期限 10日"])
    assert broker.verify(old, "更新期限").status == "missing"
    (new,) = broker.search(route, "更新期限").hits
    assert new.version == "2"
    index.put("training", "guide", "2", [], ["更新期限 10日"])
    assert broker.verify(new, "更新期限").status == "denied"
    index.delete("training", "guide")
    assert not broker.search(route, "更新期限").hits


def test_mcp():
    from evertome.generation.adapters.source_mcp import Server, read

    uri = "manual://hr/policy"
    route = Route(kind="mcp", target="handbook", uri=uri, tool="search")
    calls = []
    server = Server(endpoint="https://mcp.example.org/mcp", uris=[uri], tools=["search"])

    def rpc(method, params):
        calls.append(method)
        if method == "tools/call":
            return {"structuredContent": {"uris": [uri, "manual://hr/private"]}}
        assert params == {"uri": uri}
        return {
            "contents": [
                {"uri": uri, "text": "期限 20日"},
                {"uri": "manual://hr/private", "text": "秘密"},
            ]
        }

    for change in ({"tool": "delete"}, {"uri": uri + "/../private"}, {"target": "else"}):
        with pytest.raises(PermissionError):
            read(route.model_copy(update=change), "期限", {"handbook": server}, rpc)
    assert calls == []
    (hit,) = read(route, "期限", {"handbook": server}, rpc)
    assert hit.quote == "期限 20日"
    assert calls == ["tools/call", "resources/read"]
    for error, status in ((PermissionError, "denied"), (ConnectionError, "unavailable")):

        def fail(*args, error=error):
            raise error

        policy = Policy(routes=(route,))
        broker = Broker(
            policy,
            lambda policy=policy: policy,
            lambda r, q, fail=fail: read(r, q, {"handbook": server}, fail),
        )
        assert broker.search(route, "期限").status == status


def test_japanese_web():
    from evertome.generation.adapters.source_web import web

    route = Route(kind="web", target="docs.example.com", mode="host")
    hits = web(route, "更新期限は何日ですか", lambda url: (200, "", "<p>更新期限は30日です。</p>"))
    assert hits[0].quote == "更新期限は30日です。"


async def test_tools(tmp_path):
    from evertome.generation.adapters.claude.restricted import isolated, refuse

    for name in ("WebSearch", "WebFetch", "Bash", "Read", "Task", "Agent", "mcp__other"):
        result = await refuse({"tool_name": name})
        assert result["hookSpecificOutput"]["permissionDecision"] == "deny"
    calls = []

    async def session(prompt, options, log):
        calls.append(prompt)
        assert not options.tools and not options.allowed_tools and not options.agents
        assert options.strict_mcp_config and not options.mcp_servers
        assert not options.setting_sources and not options.add_dirs
        return "ok"

    assert await isolated("q", "claude-test", {}, tmp_path, session) == "ok"
    with pytest.raises(ValueError):
        await isolated("q", "codex", {}, tmp_path, session)
    assert calls == ["q"]


def test_import(tmp_path):
    from evertome.entrypoints.ingest import main
    from evertome.generation.adapters.source_rag import Index

    file = tmp_path / "sample.txt"
    file.write_text("概要\f更新期限は十日です")
    db = tmp_path / "demo.sqlite"
    args = [str(db), "manual", "guide"]
    main([*args, "put", "v1", str(file), "reader"])
    route = Route(kind="rag", target="manual")
    index = Index(db, "reader")
    (hit,) = index.search(route, "更新期限は何日ですか")
    assert hit.location == "2.1"
    assert not index.search(route, "契約価格は何円ですか")
    main([*args, "delete"])
    with pytest.raises(PermissionError):
        index.search(route, "更新期限")


def test_mcp_server_protocol(monkeypatch):
    import json

    from evertome.generation.adapters import source_mcp

    uri = "manual://hr/policy"
    requests = []

    class MockServer:
        def __init__(self, host, timeout):
            assert host == "mcp.example.org"

        def request(self, verb, path, body, headers):
            assert verb == "POST" and path == "/mcp"
            self.data = json.loads(body)
            requests.append(self.data["method"])
            if len(requests) > 1:
                assert headers["Mcp-Session-Id"] == "test"

        def getresponse(self):
            self.status = 200 if "id" in self.data else 202
            return self

        def getheader(self, name):
            return "test"

        def close(self):
            pass

        def read(self, size):
            result = {
                "initialize": {"protocolVersion": "2025-06-18"},
                "tools/call": {"structuredContent": {"uris": [uri]}},
                "resources/read": {"contents": [{"uri": uri, "text": "更新期限は10日です"}]},
            }[self.data["method"]]
            return json.dumps({"jsonrpc": "2.0", "id": self.data["id"], "result": result}).encode()

    monkeypatch.setattr(source_mcp, "HTTPSConnection", MockServer)
    route = Route(kind="mcp", target="hr", uri=uri, tool="search")
    server = source_mcp.Server(endpoint="https://mcp.example.org/mcp", uris=[uri], tools=["search"])
    assert (
        source_mcp.read(route, "更新期限は何日ですか", {"hr": server})[0].quote
        == "更新期限は10日です"
    )
    assert requests == ["initialize", "notifications/initialized", "tools/call", "resources/read"]
