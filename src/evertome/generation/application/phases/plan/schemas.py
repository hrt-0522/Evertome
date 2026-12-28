"""計画フェーズの役が返す形のうち、設計書そのものではないもの（計画レビューの判定）。"""

from pydantic import BaseModel, Field

from evertome.generation.domain.design import MaterialFinding


class PlanError(BaseModel):
    target: str = Field(description="直す場所。本の構成なら outline、部なら部の ID（p1 など）")
    location: str = Field(description="どこか（章の ID、節など）")
    problem: str
    fix: str = Field(description="どう直せばよいか")


class PlanFinding(MaterialFinding):
    chapter_id: str = Field(pattern=r"^ch[0-9]{2}$")


class MotionCheck(BaseModel):
    """動く教材のない説明を、動かさずに理解できるか。"""

    chapter_id: str
    section_id: str
    index: int = Field(description="points の位置（1 始まり）")
    follow: str = Field(description="読者が頭の中で追うもの。なければ「なし」")
    clear_without_motion: bool = Field(
        description="文章と止まった図だけで、goal の条件を変えた問いに答えられるようになるか"
    )
    reason: str = Field(description="そう判断した理由。1 文")

    @property
    def place(self) -> tuple[str, str, int]:
        return (self.chapter_id, self.section_id, self.index)


class PlanReview(BaseModel):
    motion_checks: list[MotionCheck] = Field(
        default_factory=list, description="指示の一覧にある説明を、1 件ずつ全部判定する"
    )
    material_findings: list[PlanFinding] = Field(default_factory=list)
    errors: list[PlanError] = Field(
        description="直さないと実行できない誤り。抜け、重なり、矛盾、要件書との食い違い"
    )
    improvements: list[str] = Field(
        default_factory=list, description="直すと良くなるが、合否には関わらないこと"
    )
    summary: str = Field(description="判定の要約（2〜3 文）")
