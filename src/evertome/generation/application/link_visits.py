"""見に行ったリンクの記録（#168）の手順：生ログから記録を足す、画面に出す一覧を作る。

人が「エージェントが Web 上の文書を実際に見に行けているか」を手元で確かめるためのもの。
エージェントの動きは変えない（確かめ役の取り直しもそのまま）。

- 記録を足すのは、バージョンを記録する区切りの前（application/versioning.py）と、
  画面で一覧を開いたとき
- 引用したかどうかは、章ごとの references.tsv の URL と照らす
- 本をまたいだ一覧は、本ごとの記録を合わせて作る

規則（結果の見分け方、URL ごとのまとめ）は domain/link_visits.py。
"""

import logging
from collections.abc import Iterable

from pydantic import BaseModel, ConfigDict, Field

from evertome.generation.application.services import BookServices
from evertome.generation.application.site.pages import read_references
from evertome.generation.domain.link_visits import (
    CitedSource,
    LinkSummary,
    LinkVisit,
    count_outcomes,
    summarize,
)

logger = logging.getLogger(__name__)


class OutcomeCounts(BaseModel):
    """WebFetch の結果ごとの回数（domain/link_visits.py の LinkOutcome と同じ 5 つ）。"""

    # API の答えでは、既定値のある項目もいつも返すので必須と約束する（#366）
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    取れた: int = 0
    転送: int = 0
    失敗: int = 0
    空: int = 0
    結果なし: int = 0


class LinkTotals(BaseModel):
    fetches: int = Field(description="WebFetch を呼んだ回数")
    searches: int = Field(description="WebSearch を呼んだ回数")
    urls: int = Field(description="見に行った URL の種類")
    outcomes: OutcomeCounts
    cited: int = Field(description="references.tsv に載っている URL の数")
    cited_unvisited: int = Field(description="引用したのに見に行った記録がない URL の数")


class LinksView(BaseModel):
    """見に行ったリンクの一覧（画面の「参照したリンク」）。"""

    books: list[str] = Field(description="本をまたいだ一覧のときの本の ID。本ごとなら空")
    totals: LinkTotals
    roles: dict[str, int] = Field(description="役ごとの呼び出しの回数（多い順）")
    phases: dict[str, int] = Field(description="フェーズごとの呼び出しの回数（多い順）")
    links: list[LinkSummary] = Field(description="URL か検索語ごと。新しく見に行った順")


def refresh_quietly(services: BookServices) -> None:
    """生ログの増えた分を記録に足す。失敗してもループと画面の操作は止めない（ログに残す）。"""
    try:
        services.link_visits.refresh()
    except Exception:
        logger.exception("見に行ったリンクの記録を更新できませんでした：%s", services.paths.root)


def cited_sources(services: BookServices) -> list[CitedSource]:
    """章ごとの references.tsv に載っている資料（URL ごと）。"""
    sources = []
    for path in sorted(services.paths.manuscript_dir.glob("*/references.tsv")):
        references, _ = read_references(path.read_text(encoding="utf-8"))
        for reference in references:
            for url in reference.urls:
                sources.append(
                    CitedSource(
                        url=url,
                        key=reference.key,
                        title=reference.title,
                        checked_on=reference.checked_on,
                        chapter_id=path.parent.name,
                    )
                )
    return sources


def book_links_view(services: BookServices) -> LinksView:
    """本 1 冊の、見に行ったリンクの一覧（画面の「参照したリンク」）。"""
    refresh_quietly(services)
    visits = services.link_visits.visits()
    return links_view([("", visit) for visit in visits], visits, cited_sources(services), books=[])


def library_links_view(books: Iterable[tuple[str, BookServices]]) -> LinksView:
    """本をまたいだ一覧。本ごとの記録を合わせる（URL ごとに、使った本を並べる）。"""
    pairs: list[tuple[str, LinkVisit]] = []
    cited: list[CitedSource] = []
    book_ids: list[str] = []
    for book_id, services in books:
        refresh_quietly(services)
        pairs += [(book_id, visit) for visit in services.link_visits.visits()]
        cited += cited_sources(services)
        book_ids.append(book_id)
    return links_view(pairs, [visit for _, visit in pairs], cited, books=book_ids)


def links_view(
    pairs: list[tuple[str, LinkVisit]],
    visits: list[LinkVisit],
    sources: list[CitedSource],
    books: list[str],
) -> LinksView:
    summaries = summarize(pairs, sources)
    fetches = [visit for visit in visits if visit.tool == "WebFetch"]
    visited_urls = [item for item in summaries if item.tool == "WebFetch" and item.visits]
    cited = [item for item in summaries if item.cited]
    return LinksView(
        books=books,
        totals=LinkTotals(
            fetches=len(fetches),
            searches=len(visits) - len(fetches),
            urls=len(visited_urls),
            outcomes=OutcomeCounts.model_validate(count_outcomes(fetches)),
            cited=len(cited),
            cited_unvisited=sum(1 for item in cited if not item.visits),
        ),
        roles=tally(visit.role for visit in visits),
        phases=tally(visit.phase for visit in visits),
        links=summaries,
    )


def tally(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))
