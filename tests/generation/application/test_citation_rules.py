"""出典の決まり（#47 の A2）：支えていない引用がいちばんまずい。出典のない主張は誤りにしない。"""

from evertome.generation.application.phases.write.prompts import CITATION_STEPS
from evertome.generation.application.prompts import (
    CITATION_ERRORS,
    CONTENT_ERRORS,
    PAGE_RULES,
    STYLE_RULES,
)

REQUIRED_ONLY = "要件書の資料の方針が「事実の主張には必ず出典を付ける」と求めているときだけ"


def test_writers_cite_only_sources_that_support_the_claim():
    style = STYLE_RULES.format(style="です・ます")
    assert "でたらめな出典を付けるより、出典なしのほうがよい" in style
    assert "事実の主張には出典を付ける。" not in style


def test_writers_replace_or_remove_an_unsupported_citation():
    page = PAGE_RULES.format(chapter_id="ch01", number=1)
    assert "まず正しい資料を探して差し替える" in page
    assert "見つからなければ、その引用（本文の" in page and "references.tsv の行）を外す" in page


def test_a_claim_without_a_source_is_an_error_only_when_the_requirements_demand_it():
    for errors in (CONTENT_ERRORS, CITATION_ERRORS):
        lines = [line for line in errors.splitlines() if "出典" in line and "ない" in line]
        assert lines, errors
        for line in lines:
            if "支えていない" in line or "資料が付いていない" in line:
                continue
            assert REQUIRED_ONLY in line, line
    assert REQUIRED_ONLY in CITATION_STEPS
    assert "資料が主張を支えていない" in CITATION_ERRORS  # いちばんまずいものは、今までどおり誤り
