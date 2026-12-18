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
