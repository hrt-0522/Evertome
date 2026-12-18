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
