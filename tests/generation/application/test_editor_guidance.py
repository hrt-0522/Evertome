"""計算欄（読者が値を書き換えて動かす欄）を、本文が案内しているか。"""

import pytest
from book_fixtures import write_two_chapter_book

from evertome.entrypoints.bootstrap import open_book
from evertome.generation.application import revisions
from evertome.generation.application.site.lessons import unguided_editors

DETAIL = {
    "sections": [
        {"id": "3.1", "points": ["前置き"]},
        {
            "id": "3.2",
            "points": [
                {"topic": "真ん中を求める", "kinds": ["svg", "editor"], "editor": {"source": "lo"}}
            ],
        },
    ]
}


def draft(body: str) -> str:
    return f'<h2 id="s3-1">3.1 前置き</h2><p>計算欄はない。</p><h2 id="s3-2">3.2 真ん中</h2>{body}'


@pytest.mark.parametrize(
    "body",
    [
        "<p>真ん中は (lo + hi) // 2 です。</p>",
        "<p>真ん中です。</p><pre><code># 値を書き換える</code></pre>",  # コードの中は案内でない
    ],
)
def test_an_editor_the_text_never_mentions_is_reported(body):
    (problem,) = unguided_editors(DETAIL, draft(body))
    assert problem.startswith("3.2 ") and "真ん中を求める" in problem


@pytest.mark.parametrize(
    "body",
    ["<p>下の計算欄で確かめます。</p>", "<p>lo を 5 に<strong>書き換え</strong>てみましょう。</p>"],
)
def test_an_editor_the_text_introduces_is_fine(body):
    assert unguided_editors(DETAIL, draft(body)) == []


def test_a_missing_guide_becomes_a_revision_item(tmp_path, monkeypatch):
    write_two_chapter_book(tmp_path)
    problem = "1.1 の計算欄「和」を、本文が案内していない"
    monkeypatch.setattr(revisions, "unguided_editors", lambda detail, fragment: [problem])
    found = [c for c in revisions.check_candidates(open_book(tmp_path)) if c[1] == problem]
    assert found and all(kind == "fix" and "書き換え" in ask for _, _, ask, kind in found)
