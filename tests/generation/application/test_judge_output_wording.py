"""振り分け役は、設計で決まっている掲載コードの出力より、本文の側を直す案を先に選ぶ。"""

from evertome.generation.application.phases.revise.prompts import judge_prompt
from evertome.generation.domain.revisions import RevisionItem

DESIGN = {"outline": {"title": "本", "summary": "流れ", "parts": []}, "parts": []}


def test_judge_prefers_the_text_over_a_fixed_output():
    item = RevisionItem(
        id="r0001",
        status="candidate",
        source="finish",
        pages=["ch02"],
        problem="出力の言い方が本文と違う",
        created_at="",
        updated_at="",
    )
    prompt = judge_prompt({}, DESIGN, [item], [], "")
    assert "掲載コードの標準出力とファイル名は、設計書で決まっている" in prompt
    assert "本文・図・キャプションの言葉を出力に合わせて片づくなら、そう直す" in prompt
    # 誤った出力を、本文を合わせてごまかさない
    assert "出力の値が誤っている、または読者が取り違えるときは、出力を直す" in prompt
