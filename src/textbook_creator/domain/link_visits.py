"""見に行ったリンクの記録（#168）の規則：記録の 1 件、取得の結果の見分け方、URL ごとのまとめ。

エージェントが本を作るなかで、Web 上の文書を実際に見に行けているか（どのリンクを見に行き、
取れたか・失敗したか）を、人が手元で確かめるためのもの。エージェントの動きは変えない。

- 記録の 1 件は、道具の呼び出し 1 回（WebFetch の URL か、WebSearch の検索語）
- 結果は、道具の返事だけで決める（推論は使わない）。返事の頭は確かめ用に短く残す。
  ページの写しは残さない
- 引用したかどうかは、章ごとの references.tsv の URL と照らして付ける
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field

from textbook_creator.common.text import shorten

LinkTool = Literal["WebFetch", "WebSearch"]

LINK_TOOLS: tuple[LinkTool, ...] = ("WebFetch", "WebSearch")

LinkOutcome = Literal["取れた", "転送", "失敗", "空", "結果なし"]

OUTCOMES: tuple[LinkOutcome, ...] = ("取れた", "転送", "失敗", "空", "結果なし")

REDIRECT_PREFIX = "REDIRECT DETECTED"

# WebFetch の返事の頭（新しいバージョン）：
# 「Fetched <URL> from … (HTTP 200 OK, text/html, 9279 characters」
FETCH_HEADER = re.compile(r"\(HTTP (\d{3})[^,)]*(?:, [^,)]*)?(?:, (\d+) characters)?")

DETAIL_LIMIT = 200  # 返事の頭・失敗の理由として残す長さ

PROMPT_LIMIT = 200  # 何を見に行ったか（WebFetch に渡した問い）として残す長さ


class LinkVisit(BaseModel):
    """道具の呼び出し 1 回。research/visits.jsonl の 1 行。"""

    tool: LinkTool
    target: str = Field(description="WebFetch なら URL、WebSearch なら検索語")
    at: str = Field(description="呼んだ時刻（ISO 8601）")
    phase: str = Field(description="フェーズ（グラフの名前か、要件定義・チャット）")
    role: str = Field(description="呼んだ役（writer・citation_reviewer など）")
    place: str = Field(
        default="",
        description="どこの作業か：章（ch01）・部（p1）・修正項目（r0001）の ID。なければ空",
    )
    outcome: LinkOutcome
    detail: str = Field(default="", description="失敗の理由・転送先・返事の頭")
    prompt: str = Field(default="", description="WebFetch に渡した問い（何を確かめに行ったか）")
    status: int | None = Field(default=None, description="HTTP の状態コード（返事に書いてあれば）")
    characters: int | None = Field(default=None, description="取れたページの文字数（同上）")
    session: str = Field(description="生ログの場所（本のフォルダから）。読み直すときの目印")
    tool_use_id: str = Field(description="道具の呼び出しの ID。同じ呼び出しを二重に数えない")


def fetch_header(content: str | None) -> tuple[int | None, int | None]:
    """WebFetch の返事の頭から、HTTP の状態コードと文字数。

    書いていないバージョンの返事なら None。
    """
    match = FETCH_HEADER.search((content or "")[:500])
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2)) if match.group(2) else None


def classify_result(is_error: bool, content: str | None) -> tuple[LinkOutcome, str]:
    """道具の返事から、結果と、その中身の短い説明を決める。

    WebFetch は転送を自分では追わず、転送先を返事に書いて返す。そのときは「転送」にする
    （エージェントがその先を取り直したかは、次の呼び出しとして別に残る）。
    返事の頭に HTTP の状態コードがあり、400 以上なら、中身が返っていても「失敗」にする。
    """
    if content is None:
        return "結果なし", ""
    text = content.strip()
    if is_error:
        return "失敗", shorten(text, DETAIL_LIMIT)
    if text.startswith(REDIRECT_PREFIX):
        for line in text.splitlines():
            if line.strip().startswith("Redirect URL"):
                return "転送", shorten(line.split(":", 1)[1].split("(")[0], DETAIL_LIMIT)
        return "転送", shorten(text, DETAIL_LIMIT)
    if not text:
        return "空", ""
    status, _ = fetch_header(text)
    if status is not None and status >= 400:
        return "失敗", shorten(text, DETAIL_LIMIT)
    return "取れた", shorten(text, DETAIL_LIMIT)


def normalize_url(url: str) -> str:
    """同じ文書を指す URL をそろえる：前後の空白、# のあと、スキームとホストの大小文字。

    パスと ? のあとは変えない（別の文書を指すことがある）。
    """
    url = url.strip()
    try:
        parts = urlsplit(url)
    except ValueError:
        return url
    if not parts.scheme or not parts.netloc:
        return url
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, parts.query, ""))


@dataclass(frozen=True)
class CitedSource:
    """章の references.tsv に載っている資料（引用した資料）。"""

    url: str
    key: str
    title: str
    checked_on: str
    chapter_id: str


class LinkSummary(BaseModel):
    """URL（か検索語）ごとのまとめ。画面の一覧の 1 行。"""

    # API の答えでは、既定値のある項目もいつも返すので必須と約束する（#366）
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    tool: LinkTool
    target: str
    visits: int
    outcomes: dict[str, int] = Field(description="結果ごとの回数")
    first_at: str
    last_at: str
    last_outcome: LinkOutcome
    last_detail: str = ""
    last_status: int | None = None
    phases: list[str]
    roles: list[str]
    places: list[str] = Field(description="章・部・修正項目の ID")
    books: list[str] = Field(default_factory=list, description="本をまたいだ一覧のときの本の ID")
    cited: bool = Field(default=False, description="どれかの章の references.tsv に載っているか")
    title: str = Field(default="", description="references.tsv の題")
    checked_on: str = Field(default="", description="references.tsv の確認日（いちばん新しいもの）")
    cited_in: list[str] = Field(default_factory=list, description="引用した章")


def summarize(
    visits: Iterable[tuple[str, LinkVisit]], cited: Iterable[CitedSource] = ()
) -> list[LinkSummary]:
    """記録を URL（か検索語）ごとにまとめる。visits は（本の ID, 記録）。新しく見に行った順に返す。

    引用した資料で、記録に 1 度も出てこないもの（取り込んだ本や、記録を始める前の本）も、
    見に行った回数 0 として載せる（引用したのに見に行った記録がない、と分かるように）。
    """
    groups: dict[tuple[LinkTool, str], list[tuple[str, LinkVisit]]] = {}
    for book_id, visit in visits:
        target = normalize_url(visit.target) if visit.tool == "WebFetch" else visit.target.strip()
        groups.setdefault((visit.tool, target), []).append((book_id, visit))

    sources: dict[str, list[CitedSource]] = {}
    for source in cited:
        sources.setdefault(normalize_url(source.url), []).append(source)

    summaries: list[LinkSummary] = []
    for (tool, target), items in groups.items():
        ordered = sorted(items, key=lambda item: item[1].at)
        last = ordered[-1][1]
        outcomes: dict[str, int] = {}
        for _, visit in ordered:
            outcomes[visit.outcome] = outcomes.get(visit.outcome, 0) + 1
        summary = LinkSummary(
            tool=tool,
            target=target,
            visits=len(ordered),
            outcomes=outcomes,
            first_at=ordered[0][1].at,
            last_at=last.at,
            last_outcome=last.outcome,
            last_detail=last.detail,
            last_status=last.status,
            phases=unique(visit.phase for _, visit in ordered),
            roles=unique(visit.role for _, visit in ordered),
            places=sorted(unique(visit.place for _, visit in ordered if visit.place)),
            books=unique(book_id for book_id, _ in ordered if book_id),
        )
        if tool == "WebFetch":
            mark_cited(summary, sources.pop(target, []))
        summaries.append(summary)

    for url, unvisited in sources.items():
        summary = LinkSummary(
            tool="WebFetch",
            target=url,
            visits=0,
            outcomes={},
            first_at="",
            last_at="",
            last_outcome="結果なし",
            phases=[],
            roles=[],
            places=[],
        )
        mark_cited(summary, unvisited)
        summaries.append(summary)

    return sorted(summaries, key=lambda summary: summary.last_at, reverse=True)


def mark_cited(summary: LinkSummary, sources: list[CitedSource]) -> None:
    if not sources:
        return
    summary.cited = True
    summary.title = sources[0].title
    summary.checked_on = max(source.checked_on for source in sources)
    summary.cited_in = sorted(unique(source.chapter_id for source in sources))


def unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(values))


def count_outcomes(visits: Iterable[LinkVisit]) -> dict[str, int]:
    counts: dict[str, int] = dict.fromkeys(OUTCOMES, 0)
    for visit in visits:
        counts[visit.outcome] += 1
    return counts
