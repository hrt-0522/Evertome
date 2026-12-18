"""本の取得許可。未設定だけを呼び出し側で従来の処理に渡す。"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Route(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["web", "rag", "mcp"]
    target: str = Field(min_length=1, max_length=512)
    mode: Literal["exact", "tree", "host", "subdomains"] = "exact"
    uri: str = ""
    tool: str = ""


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    routes: tuple[Route, ...] = Field(default=(), max_length=16)


@dataclass(frozen=True)
class Evidence:
    route: Route
    document: str
    version: str
    location: str
    quote: str


@dataclass(frozen=True)
class Result:
    status: Literal["denied", "missing", "unavailable", "ok"]
    hits: tuple[Evidence, ...] = ()


@dataclass(frozen=True)
class Broker:
    start: Policy
    current: Callable[[], Policy]
    fetch: Callable[[Route, str], list[Evidence]]

    def search(self, route: Route, question: str) -> Result:
        if route not in self.start.routes or route not in self.current().routes:
            return Result("denied")
        try:
            hits = tuple(self.fetch(route, question))
        except PermissionError:
            return Result("denied")
        except (OSError, ValueError, TimeoutError):
            return Result("unavailable")
        if route not in self.current().routes or any(h.route != route for h in hits):
            return Result("denied")
        return Result("ok", hits) if hits else Result("missing")

    def verify(self, evidence: Evidence, question: str) -> Result:
        fresh = self.search(evidence.route, question)
        if fresh.status != "ok":
            return fresh
        return Result("ok", (evidence,)) if evidence in fresh.hits else Result("missing")


def matches(question: str, line: str) -> bool:
    """空白を含まない日本語も、内容語の連続一致で探す。"""
    import re

    text = line.casefold()
    for term in re.findall(r"[一-龥ァ-ヶー]+|[a-z0-9]+|[ぁ-ん]{3,}", question.casefold()):
        if term in text and len(term) >= 2:
            return True
    return False
