"""実行フェーズの役が返す形（構造化した出力）と、決めごと台帳の項目の形。

役はファイルに判定を書かない。この形で返し、受け取る関数が write/ に書く。
合否もモデルに決めさせず、ここの規則で決める。
"""

from typing import Literal

from pydantic import BaseModel, Field

LedgerKind = Literal["用語", "定義", "数値", "バージョン", "名前", "命名の規則", "表記"]


class LedgerCandidate(BaseModel):
    """執筆がその章で決めたこと（台帳に入れる候補）。"""

    kind: LedgerKind = Field(
        description="種類。用語・定義・数値・バージョン・名前（API や関数、製品）・命名の規則・表記"
    )
    subject: str = Field(description="何についての決めごとか（例：用語「メモリ」、CodeBuild の版）")
    value: str = Field(description="この本での正しい書き方・値")
    avoid: list[str] = Field(
        default_factory=list,
        description="使ってはいけない言い方（揺れの候補）。本文にそのまま出てはいけない文字列だけを書く",
    )
    basis: str = Field(description="根拠。資料のキーか URL、または決めた理由")


LedgerStatus = Literal["decided", "candidate", "rejected"]


class LedgerEntry(LedgerCandidate):
    decided_in: str = Field(description="決めた章の ID。計画で決めたものは「計画」")
    id: str = Field(default="", description="台帳の中の番号（L001 など）。保存するときに振る")
    status: LedgerStatus = Field(
        default="decided",
        description=(
            "decided：決定（機械の検査とすべての役が守る）。candidate：候補（人が承認するまで使わない）。"
            "rejected：人が却下した（同じ候補をまた足さないために残す）"
        ),
    )
    note: str = Field(
        default="",
        description="候補を人に回した理由や、自動で決めた理由（画面に出す）",
    )


class WriterReport(BaseModel):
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


class Review(BaseModel):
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

    @property
    def passed(self) -> bool:
        """誤りが 0 件で、前の周の誤りがすべて直っていれば合格。

        直っていない前の周の誤りを errors に入れ忘れても、不合格になるようにしておく。
        """
        return not self.errors and all(check.fixed for check in self.previous_error_checks)


CONTENT_REVIEW = "ContentReview"
CITATION_REVIEW = "CitationReview"


def schema_titled(model: type[BaseModel], title: str) -> dict:
    """同じ形でも、役ごとに別の名前を付ける（作り物の応答をこの名前で選ぶ）。"""
    return {**model.model_json_schema(), "title": title}
