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
