"""分割前の呼び出しと構造化出力を維持する。"""

from typing import get_type_hints

from evertome.generation.domain import design
from evertome.generation.domain.design import detail, materials, outline


def test_design_contract():
    assert design.Outline is outline.Outline
    assert design.PartDetail is detail.PartDetail
    assert design.Practice is materials.Practice
    assert get_type_hints(detail.PartDetail)["chapters"] == list[design.ChapterDetail]
    assert get_type_hints(design.Explanation)["practice"] == design.Practice | None
    for root in (design.Outline, design.PartDetail):
        schema = root.model_json_schema()
        assert schema["title"] == root.__name__
        assert root.model_rebuild(force=True)
        assert root.model_json_schema() == schema
