"""設計書の形。計画エージェントは構造化した出力でこの形を返す。

設計書 = 本の構成（Outline）＋ 部ごとの細分化（PartDetail）。実行フェーズは設計書だけを読む。
"""

from pydantic import BaseModel, Field


class ChapterPlan(BaseModel):
    id: str = Field(description="章の ID。ch01 のように 2 桁の番号")
    title: str
    scope: str = Field(description="この章で扱うこと（2〜3 文）")
    out_of_scope: str = Field(default="", description="この章では扱わず、ほかの章に任せること")
    depends_on: list[str] = Field(default_factory=list, description="先に読む必要がある章の ID")
    key_sources: list[str] = Field(
        default_factory=list, description="根拠にする一次資料（URL か名前）"
    )


class PartPlan(BaseModel):
    id: str = Field(description="部の ID。p1 のように")
    title: str
    goal: str = Field(description="この部を読み終えるとできること")
    chapters: list[ChapterPlan]


class Term(BaseModel):
    term: str
    definition: str
    first_chapter: str = Field(description="最初に定義する章の ID")


class RequiredAsset(BaseModel):
    """執筆が自分では用意できず、人が入手して assets/<id>/ に置く素材（公式のアイコンなど）。"""

    id: str = Field(description="置くフォルダの名前（assets/<id>/）。英小文字・数字・ハイフン")
    title: str = Field(description="何の素材か（例：AWS 公式アーキテクチャアイコン）")
    purpose: str = Field(description="本の中で何に使うか")
    source: str = Field(description="入手先（公式の配布ページの URL）")
    steps: list[str] = Field(
        description="人がやる手順（どこから何を取ってきて、どう展開し、どのファイルを置くか）"
    )
    files: str = Field(
        description="置いたかを確かめるファイルの形（assets/<id>/ からの glob。例：**/*.svg）"
    )
    chapters: list[str] = Field(description="この素材を使う章の ID")


class AppendixPlan(BaseModel):
    """付録（章の後ろに置く、本文の章ではないページ）。原稿は manuscript/<id>/draft.html。"""

    id: str = Field(description="付録の ID。appA のように app と英大文字 1 字")
    title: str
    scope: str = Field(default="", description="この付録に載せること")


class Outline(BaseModel):
    title: str
    summary: str = Field(description="本全体の流れ（3〜5 文）")
    parts: list[PartPlan]
    glossary: list[Term] = Field(default_factory=list, description="本の中で表記を揃える用語")
    conventions: list[str] = Field(
        default_factory=list, description="本全体の決まり（表記、コードの書き方など）"
    )
    assumptions: list[str] = Field(
        default_factory=list, description="要件書で決めきれず、仮定したこと"
    )
    required_assets: list[RequiredAsset] = Field(
        default_factory=list,
        description="人が入手して置く素材（執筆が自分で用意できないもの）。なければ空",
    )
    appendices: list[AppendixPlan] = Field(
        default_factory=list, description="付録（開発環境の準備、コードの一覧など）。なければ空"
    )


class SectionPlan(BaseModel):
    id: str = Field(description="節の ID。1.2 のように")
    title: str
    points: list[str] = Field(description="この節で書くこと（箇条）")


class Artifact(BaseModel):
    id: str = Field(description="図なら fig-01-1、コードなら code-01-1 のように")
    title: str
    purpose: str = Field(description="何を分からせるための図・コードか")


class ChapterDetail(BaseModel):
    chapter_id: str
    sections: list[SectionPlan]
    figures: list[Artifact] = Field(default_factory=list)
    code: list[Artifact] = Field(default_factory=list)
    acceptance: list[str] = Field(
        description="この章の合格の条件（機械か検査役が確かめられる書き方で）"
    )


class PartDetail(BaseModel):
    part_id: str
    chapters: list[ChapterDetail]


class PlanError(BaseModel):
    target: str = Field(description="直す場所。本の構成なら outline、部なら部の ID（p1 など）")
    location: str = Field(description="どこか（章の ID、節など）")
    problem: str
    fix: str = Field(description="どう直せばよいか")


class PlanReview(BaseModel):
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


def schema_of(model: type[BaseModel]) -> dict:
    return {"title": model.__name__, **model.model_json_schema()}
