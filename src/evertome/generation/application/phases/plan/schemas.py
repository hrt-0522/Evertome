"""計画フェーズの役が返す形のうち、設計書そのものではないもの（計画レビューの判定）。"""

from pydantic import BaseModel, Field

from evertome.generation.domain.design.materials import MaterialFinding


class PlanError(BaseModel):
    target: str = Field(description="直す場所。本の構成なら outline、部なら部の ID（p1 など）")
    location: str = Field(description="どこか（章の ID、節など）")
    problem: str
    fix: str = Field(description="どう直せばよいか")


class PlanFinding(MaterialFinding):
    chapter_id: str = Field(pattern=r"^ch[0-9]{2}$")


class PlanReview(BaseModel):
    material_findings: list[PlanFinding] = Field(default_factory=list)
    errors: list[PlanError] = Field(
        description="直さないと実行できない誤り。抜け、重なり、矛盾、要件書との食い違い"
    )
    improvements: list[str] = Field(
        default_factory=list, description="直すと良くなるが、合否には関わらないこと"
    )
    summary: str = Field(description="判定の要約（2〜3 文）")

    @property
    def passed(self) -> bool:
        return not self.errors
