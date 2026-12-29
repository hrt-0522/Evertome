"""計画の査読は、同じ種類の誤りを 1 周に少しずつでなく、一度に全部挙げる。"""

from evertome.generation.application.phases.plan.prompts import review_prompt


def test_reviewer_is_asked_to_list_every_place_at_once():
    error = {"target": "p1", "location": "6.4", "problem": "「償却」がない", "fix": "足す"}
    first = review_prompt({}, {}, [], [], 1)
    again = review_prompt({}, {}, [], [error], 2)
    for prompt in (first, again):
        assert "同じ種類の誤りがほかにないかを、設計の全体で探し" in prompt
        assert "見つけた場所を全部、この周の errors に入れる" in prompt
    # 新しく誤りを増やさない決まりが、同じ種類の残りを隠す理由にならないようにする
    assert "前の周の誤りと同じ種類の残りは、この周にまとめて挙げます" in again
    assert "前の周の誤りと同じ種類の残り" not in first
