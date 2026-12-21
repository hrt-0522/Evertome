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


RATE = dict(start=4, rate=0.25, steps=3, expected=0.5)
CODE = dict(language="python-int-v1", source="print(25)", expected="25")


@pytest.mark.parametrize(
    "change",
    [
        dict(editor=None),
        dict(animation=None),
        dict(editor=dict(CODE, language="text")),
        dict(editor=dict(CODE, source="print(26)", expected="26")),
        dict(editor=dict(CODE, source="print(2)\nprint(5)", expected="2\n5")),
        dict(video=dict(description="別の例", gradient=dict(RATE, start=8, expected=1))),
        dict(video=dict(description="素材", file="a.webm", transcript="別の例")),
        dict(link="javascript"),
    ],
)
def test_link_requires_one_matching_percent_and_same_video(change):
    point = dict(
        POINT, editor=CODE, animation=RATE, kinds=["editor", "animation"], link="rate-percent"
    )
    assert section(point).points[0].link == "rate-percent"
    if "video" in change:
        point["kinds"].append("video")
    with pytest.raises(ValidationError):
        section(point | change)
