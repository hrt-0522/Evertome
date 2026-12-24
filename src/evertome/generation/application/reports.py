"""役が返す判定と報告の形（構造化した出力）。実行・仕上げ・修正のフェーズで共通に使う。

役はファイルに判定を書かない。この形で返し、受け取る関数が書く。
合否もモデルに決めさせず、ここの規則で決める。
台帳の候補と項目の形は domain/ledger.py。
"""

from typing import Literal

from pydantic import BaseModel, Field

from evertome.generation.domain.design.materials import MaterialFinding
from evertome.generation.domain.ledger import LedgerCandidate
from evertome.generation.domain.review.findings import Assignment


class WriterReport(BaseModel):
    material_findings: list[MaterialFinding] = Field(default_factory=list)
    summary: str = Field(description="この周にしたことの要約（2〜3 文）")
    decisions: list[str] = Field(
        default_factory=list,
        description="判断したこと（設計書や要件書で決まっておらず、自分で決めたこと）と、その理由",
    )
    ledger_candidates: list[LedgerCandidate] = Field(
        default_factory=list,
        description="この章で決めた、ほかの章でもぶれてはいけないこと。台帳に既にあるものは書かない",
    )
    plan_problems: list[str] = Field(
        default_factory=list,
        description="設計書の誤りに気づいたら、その内容（直せないまま書いたこと）",
    )


class ReviewError(BaseModel):
    """合格を止める指摘。"""

    assignments: list[Assignment] = Field(
        default_factory=list, description="修正担当と対象ページ。担当ごとに1件"
    )
    location: str = Field(description="場所。節の番号、図・表の番号、ファイルと行")
    problem: str = Field(description="何が問題か")
    reason: str = Field(description="なぜ誤りか。根拠（資料、ほかの章、コードの動き）")
    fix: str = Field(description="書き手がそのまま直せる具体的な直し方")


class Improvement(BaseModel):
    """合格を止めない指摘。仕上げでまとめて扱う。"""

    location: str
    suggestion: str = Field(description="何をどう直すとよいか")
    found_outside_scope: bool = Field(
        default=False, description="再検査の範囲の外で気づいた点なら true"
    )


class PreviousErrorCheck(BaseModel):
    """再検査のとき、前の周の誤りが直ったか。"""

    previous_error: str = Field(description="前の周の誤りの要約（場所と内容）")
    fixed: bool
    note: str = Field(description="確かめた内容。直っていなければ何が残っているか")


class CheckedSource(BaseModel):
    """出典の検査で確かめた出典。"""

    key: str = Field(description="references.tsv のキー")
    claim: str = Field(description="確かめた本文の主張の要約")
    result: Literal["支えている", "言い過ぎ", "支えていない", "確認できなかった"]


class LearningCheck(BaseModel, allow_inf_nan=False):
    chapter: str
    id: str
    anchor: str
    diagnosis: str
    transfer: str
    actual: list[float] = Field(default_factory=list)


class Review(BaseModel):
    learning_checks: list[LearningCheck] = Field(default_factory=list)
    material_findings: list[MaterialFinding] = Field(default_factory=list)
    scope: str = Field(description="検査した範囲（初回は章全体、再検査は前の周の誤りと差分）")
    previous_error_checks: list[PreviousErrorCheck] = Field(
        default_factory=list, description="再検査のときだけ。初回は空"
    )
    errors: list[ReviewError] = Field(description="誤り。重要な順。なければ空")
    improvements: list[Improvement] = Field(default_factory=list)
    checked_sources: list[CheckedSource] = Field(
        default_factory=list, description="出典の検査だけが使う。内容の検査は空"
    )
    limitations: str = Field(default="", description="確かめられなかったこと（開けない資料など）")

    def assignment_error(self, pages: list[str]) -> str:
        for error in self.errors:
            for assignment in error.assignments:
                if assignment.chapter not in pages and (assignment.chapter or len(pages) != 1):
                    return "assignments の chapter に対象ページの ID を指定してください。"
        return ""

    @property
    def passed(self) -> bool:
        """誤りが 0 件で、前の周の誤りがすべて直っていれば合格。

        直っていない前の周の誤りを errors に入れ忘れても、不合格になるようにしておく。
        """
        return not self.errors and all(check.fixed for check in self.previous_error_checks)


CONTENT_REVIEW = "ContentReview"


CITATION_REVIEW = "CitationReview"


def schema_titled(model: type[BaseModel], title: str | None = None) -> dict:
    """構造化した出力の形。同じ形でも、役ごとに別の名前を付けられる（作り物の応答をこの名前で
    選ぶ）。title を渡さなければ型の名前。"""
    return {**model.model_json_schema(), "title": title or model.__name__}


# ---- コードの検証役（#68） ----


class VerifyRun(BaseModel):
    command: str = Field(description="実際に動かしたコマンド（本のフォルダからの相対パスで）")
    files: list[str] = Field(
        description="このコマンドで確かめた章のコード（code/<章>/… のパス。1 つ以上）"
    )
    exit_code: int = Field(description="コマンドの終了コード（実際の値をそのまま）")
    mocked: str = Field(
        default="", description="作り物に差し替えたもの（外の API・クラウド・CLI のログインなど）"
    )
    summary: str = Field(description="出力の要点。失敗なら、どこで何のエラーが出たか")
    # 必須：執筆役はここから値を写し、関門はこのファイルを確かめる。省けると、書き漏らし 1 つで
    # 合格していた試行が落ちる（#326）
    log: str = Field(
        min_length=1,
        description="このコマンドの出力（標準出力と標準エラー）をそのまま保存したファイル"
        "（verify/<章>/…。本のフォルダからの相対パス）。どのコマンドにも必ず書く",
    )


class NotExecutable(BaseModel):
    file: str = Field(description="動かすものではない章のファイル（code/<章>/…）")
    reason: str = Field(description="なぜ動かさないか（データ・設定の例 など）")


class VerifyProblem(BaseModel):
    file: str = Field(
        description="問題のあるコード（code/<章>/…）か、本文（manuscript/<章>/draft.html）"
    )
    location: str = Field(description="行や関数・コマンドの場所")
    problem: str = Field(description="何が間違っているか（使い方の誤り・動かない理由）")
    fix: str = Field(description="執筆役への直し方の提案")


class VerifyReport(BaseModel):
    runs: list[VerifyRun] = Field(description="動かしたコマンドと結果")
    not_executable: list[NotExecutable] = Field(
        default_factory=list, description="動かすものではないファイル"
    )
    problems: list[VerifyProblem] = Field(
        default_factory=list, description="執筆役に直してほしいこと"
    )
    environment: str = Field(
        description="動かした環境（言語とバージョン、入れたパッケージとバージョン）"
    )


CODE_VERIFY = "CodeVerify"
