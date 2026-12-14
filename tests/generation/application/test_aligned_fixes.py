"""指摘を直したら、同じことを言うほかの場所も直した内容にそろえる（#328）。

CCAR-P の ch17 は、2 回の試行とも 2 周目で「前の周の誤りはすべて直ったが、直した本文と
図の注記・alt・台帳の候補が食い違う」という新しい誤りで落ちた。執筆役と直す役のどちらにも、
そろえる場所を名指しした手順があることを確かめる。
"""

import pytest

from evertome.generation.application.phases.revise import prompts as revise_prompts
from evertome.generation.application.phases.write import prompts as write_prompts

PLACES = (
    "図の中の文字",
    "aria-label",
    "alt",
    "キャプション",
    "references.tsv",
    "ledger_candidates",
)


@pytest.mark.parametrize(
    "steps", [write_prompts.WRITER_STEPS, revise_prompts.FIXER_STEPS], ids=["writer", "fixer"]
)
def test_fix_steps_align_every_place_that_says_the_same_thing(steps):
    assert "同じことを言っている場所" in steps
    for place in PLACES:
        assert place in steps
    assert "ついでの書き換えではなく" in steps
