"""表紙に使う計画の導出。"""

from typing import Any

from evertome.generation.domain.layout import COVER_ID

from .outline import chapter_numbers

TOC_MARKER = "<!--TOC-->"


def cover_plan(outline: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """表紙の本文の設計（部・章・細分化の形。#80）。計画エージェントは作らず、設計書から決める。

    表紙は設計書の題・要約・部と章の並び・付録だけから書くので、それが変われば設計も変わる
    （実行フェーズは設計の印が変わった表紙を書き直す）。
    """
    numbers = chapter_numbers(outline)
    parts = [
        {
            "title": part.get("title", ""),
            "chapters": [
                f"第 {numbers[chapter['id']]} 章　{chapter.get('title', '')}"
                for chapter in part.get("chapters", [])
            ],
        }
        for part in outline.get("parts", [])
    ]
    appendices = [appendix.get("title", "") for appendix in outline.get("appendices", [])]
    chapter = {
        "id": COVER_ID,
        "title": "表紙の本文",
        "scope": (
            "本の目次のページ（site/index.html）に、本の題の下に載せる本文。読者が最初に読む。"
            "この本が何を、どの順で、何のために扱うかを伝え、本全体の全体像を図 1 枚で示し、"
            "最後に目次を置く。"
        ),
        "out_of_scope": (
            "章の中身の説明（各章で扱う）。章の要約を章ごとに並べ直すこと（目次と重なる）。"
        ),
        "depends_on": list(numbers),
        "key_sources": [],
        "book": {
            "title": outline.get("title", ""),
            "summary": outline.get("summary", ""),
            "parts": parts,
            "appendices": appendices,
        },
    }
    detail = {
        "chapter_id": COVER_ID,
        "sections": [
            {
                "id": "0.1",
                "title": "本書の構成と読み方",
                "points": [
                    "この本が誰の何のための本か、読み終えると何ができるか（要件書の読者と目標から）",
                    "部の構成（各部が何を扱い、どうつながるか）と、読む順序（飛ばしてよい章があれば）",
                ],
            },
            {
                "id": "0.2",
                "title": "全体像",
                "points": [
                    "本全体で扱うものの全体像を図 0-1 で示し、"
                    "図の読み方と、どの部・章で扱うかを書く",
                ],
            },
            {
                "id": "0.3",
                "title": "目次",
                "points": [
                    f"見出しのあとに {TOC_MARKER} とだけ書く"
                    "（プログラムが部と章の目次に差し替える）",
                ],
            },
        ],
        "figures": [
            {
                "id": "fig-00-1",
                "title": "本書の全体像",
                "purpose": "本で扱うものと、そのつながりを 1 枚で示し、どの部・章で扱うかを添える",
            }
        ],
        "code": [],
        "acceptance": [
            "節 0.1〜0.3 がこの順にある",
            "図 0-1 があり、本で扱うものと各部・章との対応が読み取れる",
            f"0.3 に {TOC_MARKER} がある（目次を自分で書かない）",
            "章の中身を先回りして説明していない",
        ],
    }
    return {"id": "front", "title": "表紙"}, chapter, detail
