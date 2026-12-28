"""検査役に渡す「誤り」と「改善」の線引き。"""

from evertome.generation.application.prompts import CONTENT_ERRORS, CONTENT_IMPROVEMENTS


def test_a_notation_rule_in_the_ledger_does_not_fail_a_chapter_by_itself():
    # 使わない言い方は機械の検査が止める。検査役が台帳の「正しい値」を読んで章を落とさない
    assert "台帳にあるものは誤り" not in CONTENT_IMPROVEMENTS
    assert "台帳にあっても" in CONTENT_IMPROVEMENTS
    assert "数値・定義" in CONTENT_ERRORS
