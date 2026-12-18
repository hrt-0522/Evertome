"""本・本の設定・進行（ループ）・サーバーの様子の型（#144）。"""

from typing import Annotated, Literal

from pydantic import ConfigDict, Field, model_validator

from evertome.entrypoints.api.schemas.common import ApiModel, JsonSchemaDocument, NoteValue
from evertome.entrypoints.api.schemas.finish import FinishState
from evertome.entrypoints.api.schemas.revisions import RevisionCounts
from evertome.generation.application.status import YourTurnId
from evertome.generation.application.supervisor import Desired
from evertome.generation.domain.book import ChapterStatus
from evertome.generation.domain.models import Resolved
from evertome.generation.domain.sources import Policy
from evertome.workflow.runtime.run_store import RunStatus

# 送る中身の形（サーバーの確かめと同じ決まり。合わない値は 422 で、中まで届かない）
# 空白と制御文字だけの名前は受け付けない（サーバーは前後の空白を除いてから確かめる）
NAME_PATTERN = r"[^\s\x00-\x1f\x7f-\x9f]"
SLUG_PATTERN = r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"  # domain/publishing.py の SLUG_PATTERN
OPTIONAL_SLUG_PATTERN = r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)?$"
# application/books.py の DOMAIN（大文字と前後の空白は、サーバーが整える）
DOMAIN_PATTERN = r"^\s*(\*\.)?[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+\s*$"
# モデルの組み合わせの名前（domain/models.py の LINEUPS と同じ。テストで照らす。#521）
ModelLineupName = Literal[
    "production", "writers-opus", "writers-sonnet", "writers-haiku", "writers-fable"
]
Domain = Annotated[str, Field(pattern=DOMAIN_PATTERN, max_length=253)]

# ---- サーバー ----


class Health(ApiModel):
    """生きているか（鍵なしで読める）。"""

    ok: bool


class ServerInfo(ApiModel):
    """サーバーの様子。入口は起動時に api_version を見て、合わなければ更新を促す。"""

    api_version: str = Field(description="API のバージョン（/api/v1 の中の小さなバージョン）")
    books_dir: str = Field(description="本を置くフォルダ")
    started_at: float = Field(description="サーバーを起こした時刻（UNIX 時刻）")
    code_outdated: bool = Field(
        description="道具を更新したあと、サーバーが古いコードのまま動いているか"
        "（起こし直し方は動かしている場所で違うので、API では返さない）"
    )
    worker_running: bool = Field(
        description="仕事（202 で受け付けた長い処理）を動かすワーカーが動いているか。"
        "動いていなければ、受け付けた仕事は待ったまま進まない（#270）"
    )


# ---- 本 ----


class BookInfo(ApiModel):
    role_models: dict[str, Resolved] | None = None
    resolved_models: dict[str, str] | None = None
    id: str = Field(description="本の ID（books/ の下のフォルダ名）")
    name: str = Field(description="画面に出す名前")
    root: str = Field(description="本のフォルダ")
    simulate: bool = Field(description="作り物のセッションで動かす本か")
    created_at: str
    publish_slug: str = Field(description="公開用の名前（空なら未設定）")
    experiment: bool = Field(description="実験の本か（モデルを比べるための本。#521）")
    model_lineup: str = Field(description="モデルの組み合わせ（本番の本はいつも production）")
    problem_set: str = Field(
        description="実験の本の題材の問題のセット（<id>@<バージョン>。なければ空）"
    )


class IntakeFieldText(ApiModel):
    """要件書の項目 1 つの、ある言語での名前と説明。"""

    title: str
    description: str | None = None


class IntakeSpecTranslation(ApiModel):
    """要件書の形の、日本語でない言語での言い方（分野の設定が持つ。#460）。"""

    title: str
    first_message: str
    fields: dict[str, IntakeFieldText] = Field(description="項目の名前 → 名前と説明")
    options: dict[str, dict[str, str]] = Field(description="項目の名前 → 選択肢の値 → 言い方")
    problems: dict[str, str] = Field(
        description="検査の結果の code → 文（{{field}}・{{items}} などに値を差し込む）"
    )


class IntakeSpecInfo(ApiModel):
    """要件書の項目の形（要件定義の画面がフォームを作るのに使う）。"""

    title: str
    schema_: JsonSchemaDocument = Field(alias="schema")
    first_message: str = Field(description="要件定義の最初の質問（会話の初めに入る）")
    translations: dict[str, IntakeSpecTranslation] = Field(
        description="言語（en など）→ 言い方。日本語は title と schema のまま"
    )


class ChapterSummary(ApiModel):
    id: str
    title: str
    part_id: str
    status: ChapterStatus
    status_label: str
    attempts: int = Field(description="終えた試行の数")
    note: str = Field(description="最後の結果")
    note_code: str | None = Field(
        default=None, description="最後の結果の言い方（決まった文のとき。画面が言い直す。#470）"
    )
    note_values: dict[str, NoteValue] = Field(default_factory=dict, description="差し込む値")
    waiting_for: list[str] = Field(description="まだ置かれていない素材の ID")
    page: bool = Field(description="ページを書き出したか")


class CoverSummary(ApiModel):
    """表紙の本文（章の数には入れない）。"""

    status: ChapterStatus
    status_label: str
    attempts: int
    note: str
    note_code: str | None = Field(
        default=None, description="最後の結果の言い方（決まった文のとき。画面が言い直す。#470）"
    )
    note_values: dict[str, NoteValue] = Field(default_factory=dict, description="差し込む値")
    written: bool


class ChapterCounts(ApiModel):
    todo: int
    passed: int
    needs_human: int


class WritingProgress(ApiModel):
    """実行フェーズの進み具合。"""

    design_version: str
    counts: ChapterCounts
    waiting: int = Field(description="素材待ちの章の数")
    chapters: list[ChapterSummary]
    cover: CoverSummary
    site: bool = Field(description="本のサイトを書き出したか")
    conflicts: bool = Field(description="決めごとの食い違いの記録があるか")


class AssetTask(ApiModel):
    """人が入手して置く素材と、置いたかどうか。"""

    id: str
    title: str
    purpose: str
    source: str
    steps: list[str]
    files: str
    chapters: list[str]
    folder: str
    placed: bool
    placed_files: int


class RevisionSummary(ApiModel):
    counts: RevisionCounts
    unjudged: int = Field(description="振り分け役がまだ見ていない候補")
    yours: int = Field(description="あなたの判断待ち")


class BookSettings(ApiModel):
    """本ごとの切り替え（book.json）。"""

    sources: Policy | None = Field(None, description="未設定なら従来の Web、空の routes は取得なし")
    verify_code: bool = Field(description="章のコードを検証役が動かして確かめるか")
    verify_domains: list[str] = Field(description="検証役が取りに行ってよいデータの置き場")
    auto_revise: bool = Field(description="採用した修正項目を、見回りが自動で直すか")
    publish_slug: str = Field(description="公開用の名前（公開したサイトの URL のフォルダ名）")
    etag: str = Field(description="今の設定の印。PATCH の If-Match に付ける")


class BookSettingsUpdate(ApiModel):
    """変える設定だけを送る。"""

    sources: Policy | None = Field(None, description="未設定なら従来の Web、空の routes は取得なし")
    verify_code: bool | None = None
    verify_domains: list[Domain] | None = Field(
        default=None, description="ドメインだけ（https:// やパスは付けない）"
    )
    auto_revise: bool | None = None
    publish_slug: str | None = Field(default=None, pattern=SLUG_PATTERN)


class LatestRun(ApiModel):
    run_id: str
    graph: str
    status: RunStatus
    started_at: str
    updated_at: str
    wait_until: str | None
    wait_reason: str | None
    wait_code: str | None = Field(None, description="待ちの理由の code（#466）")
    wait_values: dict[str, str] = Field(default_factory=dict, description="待ちの理由の値")
    outcome: str | None
    graph_label: str | None
    outcome_label: str | None
    error: str | None


class LoopStatus(ApiModel):
    """本の進行（ループ）。"""

    desired: Desired = Field(description="動かしたいか（running・stopped・idle）")
    alive: bool = Field(description="ループのプロセスが動いているか")
    pid: int | None
    latest_run: LatestRun | None
    graph: str = Field(description="見ているフェーズ")
    graph_label: str
    next_graph: str = Field(description="次に Start したら始まるフェーズ")
    next_graph_label: str
    design_version: str | None
    code_outdated: bool
    restarting: bool
    message: str
    message_code: str | None = Field(None, description="知らせの code（#466）")
    message_values: dict[str, str] = Field(
        default_factory=dict, description="知らせの値（phase・following はグラフの ID）"
    )


class YourTurnItem(ApiModel):
    """あなたの番 1 つ（人の答えを待っているもの。決め方は application/status.py）。"""

    id: YourTurnId
    title: str
    count: int | None = Field(description="件数（数えられないものは null）")


class BookSummary(ApiModel):
    """本 1 冊のまとめ（本の一覧と本の画面に出す）。"""

    book: BookInfo
    intake: IntakeSpecInfo
    writing: WritingProgress | None
    assets: list[AssetTask]
    revisions: RevisionSummary | None
    finish: FinishState | None = Field(description="まだ仕上げていなければ null")
    settings: BookSettings
    status: LoopStatus | None = Field(default=None, description="読めなかったときは error に理由")
    your_turn: list[YourTurnItem] = Field(
        default_factory=list, description="あなたの番（ループを止めているものから順に）"
    )
    error: str | None = None
    etag: str = Field(description="本（book.json）の今の印。PATCH の If-Match に付ける")


class BookPage(ApiModel):
    """本の一覧の 1 ページ。"""

    items: list[BookSummary]
    next_cursor: str | None = Field(description="続きがあれば、次に cursor に渡す値")


class BookCreate(ApiModel):
    """新しい本。

    slug（英語の名前）は、本の ID・公開用の名前・控えのリポジトリ book-<slug> の名前になる。
    作り物の本（simulate）だけは slug を空にしてよい（ID は book-<8 桁>）。
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "allOf": [
                {
                    "if": {
                        "not": {
                            "properties": {"simulate": {"const": True}},
                            "required": ["simulate"],
                        }
                    },
                    "then": {
                        "properties": {"slug": {"pattern": SLUG_PATTERN}},
                        "required": ["slug"],
                    },
                },
                {
                    # 組み合わせを選べるのは実験の本だけ（ADR 0096）
                    "if": {
                        "not": {
                            "properties": {"experiment": {"const": True}},
                            "required": ["experiment"],
                        }
                    },
                    "then": {"properties": {"model_lineup": {"const": "production"}}},
                },
            ]
        },
    )

    name: str = Field(description="本の名前", pattern=NAME_PATTERN, max_length=200)
    sources: Policy | None = Field(None, description="未設定なら従来の Web、空の routes は取得なし")
    slug: str = Field(default="", pattern=OPTIONAL_SLUG_PATTERN, description="英語の名前")
    simulate: bool = Field(default=False, description="作り物のセッションで動かす")
    experiment: bool = Field(
        default=False, description="実験の本にする（モデルを比べるための本。#521）"
    )
    model_lineup: ModelLineupName = Field(
        default="production",
        description="モデルの組み合わせ。production 以外は実験の本だけ。作ったあとは替えない",
    )

    @model_validator(mode="after")
    def lineup_only_for_experiments(self) -> "BookCreate":
        if not self.experiment and self.model_lineup != "production":
            raise ValueError("モデルの組み合わせを選べるのは実験の本だけです（ADR 0003）")
        return self

    @model_validator(mode="after")
    def slug_unless_simulated(self) -> "BookCreate":
        if not self.simulate and not self.slug:
            raise ValueError(
                "英語の名前（slug）を英小文字・数字・ハイフンで入れてください"
                "（作り物の本だけは空でよい）"
            )
        return self


class CreatedBook(BookSummary):
    backup_error: str | None = Field(description="控えのリポジトリを作れなかった理由")


class BookUpdate(ApiModel):
    name: str = Field(description="画面に出す名前", pattern=NAME_PATTERN, max_length=200)


class BookTrashed(ApiModel):
    id: str
    moved_to: str = Field(description="移した先（books/ からの相対パス）")


class BookIdChangeRequest(ApiModel):
    """本の ID を移す先（英語の名前。英小文字・数字・ハイフン）。"""

    new_id: str = Field(pattern=SLUG_PATTERN)


class BookIdChange(ApiModel):
    """ID を移したあとの本。former_ids は前の ID（古い URL でも開ける）。"""

    id: str
    former_ids: list[str]
    publish_slug: str


class LoopStart(ApiModel):
    fresh: bool = Field(default=False, description="最初から動かす")
