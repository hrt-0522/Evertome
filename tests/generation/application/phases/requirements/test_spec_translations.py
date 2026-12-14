"""要件書の項目の英語と、検査の結果の code（#460）。

要件書の形は分野の設定（spec.py）が日本語で持つ。英語の画面のために、同じ設定が英語の
名前・説明・選択肢・最初の質問・検査の文も持つ。
"""

from book_fixtures import REQUIREMENTS

from evertome.generation.application.phases.requirements.model import required_problems
from evertome.generation.application.phases.requirements.spec import SPEC, validate


def test_every_field_has_english():
    english = SPEC.translations["en"]
    assert english["title"] == "Requirements doc"
    assert english["first_message"]
    for key, field in SPEC.schema["properties"].items():
        assert english["fields"][key]["title"], key
        if "description" in field:
            assert english["fields"][key]["description"], key
        for value in field.get("enum", []):
            assert english["options"][key][value], (key, value)


def test_spec_json_carries_first_message_and_translations():
    data = SPEC.to_json()
    assert data["first_message"] == SPEC.first_message
    assert data["translations"]["en"]["fields"]["theme"]["title"] == "Theme"


def test_problems_carry_a_code_and_values():
    missing = required_problems(SPEC.schema, {})
    assert missing[0].code == "missing"
    assert missing[0].values["field"] in SPEC.schema["required"]
    assert str(missing[0]).endswith("が埋まっていません")

    problems = validate({**REQUIREMENTS, "in_scope": ["A", "B"], "out_of_scope": ["A"]})
    codes = {problem.code: problem.values for problem in problems}
    assert codes["scope_overlap"] == {"items": "A"}
    assert "in_scope_too_few" in codes
    for code in codes:
        assert code in SPEC.translations["en"]["problems"]
