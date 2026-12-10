"""生ログとトレースの作り物（見に行ったリンクの記録のテスト。#168）。

形は、本物の books/ の runs/ に合わせている。
"""

import json
from pathlib import Path

RUN = "20261123-031057-write-57dc"


def line(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False) + "\n"


def fetch_call(tool_id: str, url: str, at: str) -> str:
    return line(
        {
            "type": "AssistantMessage",
            "received_at": at,
            "content": [
                {
                    "id": tool_id,
                    "name": "WebFetch",
                    "input": {"url": url, "prompt": "バージョンを確かめる"},
                }
            ],
        }
    )


def search_call(tool_id: str, query: str, at: str) -> str:
    return line(
        {
            "type": "AssistantMessage",
            "received_at": at,
            "content": [{"id": tool_id, "name": "WebSearch", "input": {"query": query}}],
        }
    )


def reply(tool_id: str, content, is_error=None) -> str:
    return line(
        {
            "type": "UserMessage",
            "content": [{"tool_use_id": tool_id, "content": content, "is_error": is_error}],
        }
    )


def write_run(root: Path, session: str, text: str, chapter_id: str = "ch01") -> Path:
    run_dir = root / "runs" / RUN
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    role = session.rsplit("-", 1)[0]
    span = {
        "name": f"invoke_agent {role}",
        "attributes": {
            "gen_ai.agent.name": role,
            "graphloop.context.chapter_id": chapter_id,
            "graphloop.session_log": f"sessions/{session}.jsonl",
        },
    }
    with (run_dir / "spans.jsonl").open("a", encoding="utf-8") as file:
        file.write(line(span))
    log = run_dir / "sessions" / f"{session}.jsonl"
    log.write_text(text, encoding="utf-8")
    return log
