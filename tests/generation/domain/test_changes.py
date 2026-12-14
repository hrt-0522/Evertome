"""本文の差分（#239）：章の原稿を段落などのまとまりに分け、まとまりごとに比べる。"""

from evertome.generation.domain.changes import blocks_of, count_changes, diff_blocks


def test_blocks_are_headings_paragraphs_list_items_and_code():
    html = (
        "<h1>章</h1><section><h2>節</h2><p>一つめの\n  段落 {{ref}}。</p>"
        "<ul><li>項目</li></ul><pre><code>print(1)\nprint(2)</code></pre>"
        "<figure><svg><text>図の字</text></svg><figcaption>図 1</figcaption></figure></section>"
    )
    assert blocks_of(html) == [
        "章",
        "節",
        "一つめの 段落 {{ref}}。",
        "項目",
        "print(1)\nprint(2)",
        "図 1",
    ]


def test_an_empty_or_missing_draft_has_no_blocks():
    assert blocks_of("") == []
    assert blocks_of("<p>  </p>") == []


def test_diff_marks_added_and_removed_and_folds_long_unchanged_runs():
    old = ["見出し", "a", "b", "c", "d", "古い段落", "e"]
    new = ["見出し", "a", "b", "c", "d", "新しい段落", "e", "足した段落"]
    blocks = diff_blocks(old, new, context=1)
    assert [(block["kind"], block["text"], block["count"]) for block in blocks] == [
        ("skipped", None, 4),
        ("same", "d", 1),
        ("removed", "古い段落", 1),
        ("added", "新しい段落", 1),
        ("same", "e", 1),
        ("added", "足した段落", 1),
    ]
    assert count_changes(blocks) == (2, 1)


def test_a_new_chapter_is_all_added():
    blocks = diff_blocks([], ["a", "b"])
    assert [block["kind"] for block in blocks] == ["added", "added"]
    assert count_changes(blocks) == (2, 0)


def test_unchanged_text_has_no_changes():
    blocks = diff_blocks(["a", "b"], ["a", "b"], context=1)
    assert count_changes(blocks) == (0, 0)
    assert [block["kind"] for block in blocks] == ["skipped"]
