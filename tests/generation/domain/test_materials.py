import pytest
from pydantic import ValidationError

from evertome.generation.domain.design import SectionPlan

POINT = dict(topic="更新", goal="収束を判断する", reason="軌跡を比較", fallback="表で読む")


def section(point):
    return SectionPlan(id="1.1", title="更新", points=[point])


def test_old_text_and_multiple_choices():
    assert section("旧形式").points == ["旧形式"]
    for kinds in ([], ["svg", "animation", "video", "editor"]):
        data = section(dict(POINT, kinds=kinds)).model_dump()
        assert data["points"][0]["goal"] == POINT["goal"]
        assert data["points"][0]["kinds"] == kinds


@pytest.mark.parametrize(
    "bad", [dict(kinds=["html"]), dict(kinds=[], goal=" "), dict(kinds=["svg", "svg"])]
)
def test_invalid_choice(bad):
    with pytest.raises(ValidationError):
        section(POINT | bad)
