"""--simulate のときの計画の役の出力（利用枠を使わずにグラフを通す）。

計画レビューは 1 周目に部 p2 の誤りを 1 件返し、2 周目に通す。
「部だけ直す」経路まで通るようにするため。
"""

import json
import re
from typing import Any

from evertome.generation.application.loops import SimulatedRequest
from evertome.generation.application.services import BookServices


def requirements_title(prompt: str) -> str:
    match = re.search(r'"title":\s*"([^"]+)"', prompt)
    return match.group(1) if match else "技術書"


def outline(prompt: str) -> dict[str, Any]:
    def chapter(number: int, title: str, depends: list[str]) -> dict[str, Any]:
        return {
            "id": f"ch{number:02d}",
            "title": title,
            "scope": f"{title}の考え方と、手を動かして確かめる手順",
            "out_of_scope": "",
            "depends_on": depends,
            "key_sources": [],
        }

    return {
        "title": requirements_title(prompt),
        "summary": "基礎を押さえてから、設計と運用に進む。",
        "parts": [
            {
                "id": "p1",
                "title": "基礎",
                "goal": "用語と全体像が分かる",
                "chapters": [chapter(1, "全体像", []), chapter(2, "基本の部品", ["ch01"])],
            },
            {
                "id": "p2",
                "title": "実践",
                "goal": "小さな仕組みを作って動かせる",
                "chapters": [chapter(3, "作ってみる", ["ch02"]), chapter(4, "運用する", ["ch03"])],
            },
        ],
        "glossary": [
            {
                "term": "エージェント",
                "definition": "道具を使って目的を果たすプログラム",
                "first_chapter": "ch01",
            }
        ],
        "conventions": ["コードは Python 3.13"],
        "assumptions": ["読者は Python の基本を知っていると仮定した"],
    }


def paper(topic: str) -> dict[str, Any]:
    return dict(
        topic=topic,
        goal=f"{topic}を説明する",
        motion=dict(change="なし", way="none", reason="二つの数を一度に見渡せる"),
        kinds=[],
        reason="二つの条件を読み比べる",
        fallback="実行した結果と期待した結果を比べます。",
        practice=dict(
            mode="paper",
            anchor=topic,
            misconception="実行できれば正しい",
            action="結果を比較",
            observe="期待値との差",
            trials=[
                dict(
                    condition=f"期待値は{n}",
                    question=f"{topic}で結果が1なら期待値{n}と一致するか",
                    options=["一致", "不一致"],
                    correct=n - 1,
                    result=f"差は{n - 1}",
                    why=f"期待値{n}から実測値1を引きます。",
                )
                for n in (1, 2)
            ],
        ),
    )


def part_detail(prompt: str) -> dict[str, Any]:
    match = re.search(r"対象の部：(\S+)", prompt)
    part_id = match.group(1) if match else "p1"
    outline_match = re.search(r"## 本の構成\n\n(\{.*?\n\})", prompt, re.S)
    chapters = ["ch01", "ch02"] if part_id == "p1" else ["ch03", "ch04"]
    if outline_match:
        data = json.loads(outline_match.group(1))
        chapters = [c["id"] for p in data["parts"] if p["id"] == part_id for c in p["chapters"]]
    return {
        "part_id": part_id,
        "chapters": [
            {
                "chapter_id": chapter_id,
                "sections": [
                    {
                        "id": f"{int(chapter_id[2:])}.1",
                        "title": "なぜ要るか",
                        "points": [paper("困りごと"), paper("解き方の方針")],
                    },
                    {
                        "id": f"{int(chapter_id[2:])}.2",
                        "title": "手を動かす",
                        "points": [paper("最小の例"), paper("結果の読み方")],
                    },
                ],
                "figures": [
                    {
                        "id": f"fig-{chapter_id[2:]}-1",
                        "title": "全体の流れ",
                        "purpose": "部品のつながりを示す",
                    }
                ],
                "code": [],
                "listings": [],
                "acceptance": ["節 2 の例が、書いたとおりに動く"],
            }
            for chapter_id in chapters
        ],
    }


def motion_checks(prompt: str) -> list[dict[str, Any]]:
    """指示の一覧にある説明を、全部「動かさずに分かる」と判定する。"""
    listed = prompt.partition("判定する説明：")[2].partition("\n\n")[0]
    return [
        dict(
            chapter_id=chapter,
            section_id=section,
            index=int(index),
            follow="なし",
            clear_without_motion=True,
            reason="二つの数を一度に見渡せる",
        )
        for chapter, section, index in re.findall(r"- (ch\d+) (\S+) #(\d+)", listed)
    ]


def review(prompt: str) -> dict[str, Any]:
    return {**judgement(prompt), "motion_checks": motion_checks(prompt)}


def judgement(prompt: str) -> dict[str, Any]:
    if "前の周の誤り" in prompt:
        return {
            "errors": [],
            "improvements": ["図を 1 つ増やすと分かりやすい"],
            "summary": "前の周の誤りは直った。",
        }
    return {
        "errors": [
            {
                "target": "p2",
                "location": "ch04",
                "problem": "合格の条件が確かめられない",
                "fix": "運用の手順を表にする、と書く",
            }
        ],
        "improvements": [],
        "summary": "部 p2 の合格の条件を直す必要がある。",
    }


RESPONDERS = {"Outline": outline, "PartDetail": part_detail, "PlanReview": review}


def respond(options: SimulatedRequest, prompt: str, services: BookServices) -> dict[str, Any]:
    output_format = options.output_format or {}
    title = output_format.get("schema", {}).get("title", "")
    return RESPONDERS[title](prompt)
