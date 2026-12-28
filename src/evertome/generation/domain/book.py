"""本 1 冊（一覧に出す名前と置き場所）と、章の進み具合（実行フェーズの progress.json の中身）と、
その状態の規則。"""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from evertome.generation.domain.layout import COVER_ID, BookPaths
from evertome.generation.domain.models import RoleModels
from evertome.generation.domain.publishing import SLUG_PATTERN
from evertome.generation.domain.sources import Policy

# 本の ID（books/ の下のフォルダ名）の規則。公開用の名前と同じく英小文字・数字・ハイフン（#207）。
# 題（日本語でよい）とは分け、作ったあとは変えない
BOOK_ID_RULE = (
    "英語の名前は、英小文字・数字・ハイフンで 63 文字までにしてください（端はハイフンにしない）"
)


def check_book_id(book_id: str) -> str:
    """本の ID を確かめ、前後の空白を除いたものを返す。規則に合わなければ ValueError。"""
    book_id = book_id.strip()
    if not SLUG_PATTERN.match(book_id):
        raise ValueError(BOOK_ID_RULE)
    return book_id


class BookMeta(BaseModel):
    """本の設定のファイル（<本>/book.json）の形。項目ごとの既定値はここだけに書く（#306）。

    知らない項目は残す（新しいバージョンの道具が書いた項目を、古い道具が消さないため）。
    ファイルに書くのは、ファイルにあった項目と変えた項目だけ（既定値で埋めない）。
    """

    model_config = ConfigDict(extra="allow")

    name: str = ""  # 作ったときの名前
    display_name: str = ""  # 人が画面で付けた名前（いちばん優先する）
    simulate: bool = False  # 作り物のセッションで動かす
    created_at: str = ""
    publish_slug: str = ""  # 公開用の名前（#74）
    former_ids: list[str] = Field(default_factory=list)  # 前の ID（#207）
    site_frozen: bool = False  # 取り込んだ本で、site/ を書き出しで変えない（#242）
    sources: Policy | None = None
    verify_code: bool = False  # 章のコードを検証役が動かして確かめるか（既定は切。#68）
    verify_domains: list[str] = Field(default_factory=list)  # 検証役が取りに行ってよい置き場（#91）
    auto_revise: bool = True  # 採用した修正項目を自動で直すか
    experiment: bool = False  # 実験の本（モデルを比べる。公開しない。#521・#522）
    model_lineup: str = "production"  # モデルの組み合わせ（domain/models.py。作るときに決める）
    problem_set: str = ""  # 実験の本の題材（問題のセットの <id>@<バージョン>。#523）
    model_snapshot: RoleModels | None = None

    def check_source_model(self) -> None:
        # 実験ブランチのモデル設定も、別の実行器に渡す前に検査する。
        snapshot_data = self.model_dump(mode="json").get("model_snapshot")
        if snapshot_data and any(
            pair[1]["choice"]["provider"] != "claude" for pair in snapshot_data.get("overrides", [])
        ):
            raise ValueError("Codex 実行器では情報源の制限を保証できません")

    def to_file(self) -> dict[str, Any]:
        """ファイルに書く形（ファイルにあった項目と、変えた項目だけ）。"""
        return self.model_dump(mode="json", exclude_unset=True)


@dataclass(frozen=True)
class Book:
    """本 1 冊。books/ の下の、book.json があるフォルダ 1 つ。"""

    id: str  # フォルダの名前（英語の識別子。#207 より前の本は、移すまで題から作った名前）
    name: str  # 画面に出す名前（人が付けた名前 → 要件書の題 → 作ったときの名前の順）
    root: Path
    simulate: bool  # 作り物のセッションで動かす（利用枠を使わずに画面と流れを試す）
    created_at: str
    publish_slug: str = ""  # 公開用の名前（公開したサイトの URL のフォルダ名。#74）
    former_ids: tuple[str, ...] = ()  # 前の ID（移す前のフォルダ名）。古い URL でも開けるように
    site_frozen: bool = False  # 取り込んだ本で、site/ を書き出しで変えない（book.json。#242）
    experiment: bool = False  # 実験の本（モデルを比べる。#521）
    model_lineup: str = "production"  # モデルの組み合わせ（domain/models.py）
    problem_set: str = ""  # 実験の本の題材（問題のセットの <id>@<バージョン>。#523）
    model_snapshot: RoleModels | None = None

    @property
    def paths(self) -> BookPaths:
        return BookPaths(self.root, site_frozen=self.site_frozen)

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "root": str(self.root),
            "simulate": self.simulate,
            "created_at": self.created_at,
            "publish_slug": self.publish_slug,
            "experiment": self.experiment,
            "model_lineup": self.model_lineup,
            **(
                {
                    "role_models": {
                        role: asdict(value) for role, value in self.model_snapshot.overrides
                    },
                    "resolved_models": self.model_snapshot.as_dict(),
                }
                if self.model_snapshot and self.experiment
                else {}
            ),
            "problem_set": self.problem_set,
        }


ChapterStatus = Literal["todo", "passed", "needs_human"]


STATUS_LABELS = {"todo": "これから", "passed": "合格", "needs_human": "要確認"}


class ChapterProgress(BaseModel):
    id: str
    title: str
    part_id: str
    plan_digest: str  # 設計書の章の中身の印。変わったら書き直す
    status: ChapterStatus = "todo"
    attempts: int = 0  # 終えた試行の数
    review_return: dict[str, Any] = Field(default_factory=dict)
    note: str = ""  # 最後の結果
    # 最後の結果の言い方の code と値（決まった文のとき。画面が言い直す。domain/node_notes.py・#470）
    note_code: str = ""
    note_values: dict[str, Any] = {}
    waiting_for: list[str] = []  # まだ置かれていない素材の ID。あるあいだは書かずに後回しにする

    @property
    def status_label(self) -> str:
        if self.status == "todo" and self.waiting_for:
            return "素材待ち"
        return STATUS_LABELS[self.status]


COVER_TITLE = "表紙の本文"
COVER_PART = "front"
APPENDIX_PART = "appendix"


def new_cover(plan_digest: str = "") -> ChapterProgress:
    """表紙の本文（#80）の進み具合。plan_digest が空なのは、表紙の設計をまだ見ていない印。"""
    return ChapterProgress(
        id=COVER_ID, title=COVER_TITLE, part_id=COVER_PART, plan_digest=plan_digest
    )


class Progress(BaseModel):
    design_version: str
    chapters: list[ChapterProgress]
    # 付録。全章のあと、表紙の前に、章と同じ試行で書く。章の数には入らない（ADR 0126）
    appendices: list[ChapterProgress] = Field(default_factory=list)
    # 表紙の本文（#80）。全章が「これから」でなくなってから、章と同じ試行で書く。
    # 章の数（counts）や次の章（next_todo）には入らない。表紙の工程より前の progress.json にはない
    cover: ChapterProgress = Field(default_factory=new_cover)

    def find(self, chapter_id: str) -> ChapterProgress:
        if chapter_id == COVER_ID:
            return self.cover
        for chapter in [*self.chapters, *self.appendices]:
            if chapter.id == chapter_id:
                return chapter
        raise KeyError(f"進み具合に {chapter_id} がありません")

    def pages(self) -> list[ChapterProgress]:
        """書くページのすべて（章・付録・表紙。書く順）。"""
        return [*self.chapters, *self.appendices, self.cover]

    def next_page(self) -> ChapterProgress | None:
        """次に書くページ。素材待ちの章が残るあいだは、付録と表紙に進まない。"""
        if (chapter := self.next_todo()) or not self.chapters_settled():
            return chapter
        return next((p for p in [*self.appendices, self.cover] if p.status == "todo"), None)

    def chapters_settled(self) -> bool:
        """書く章が残っていないか（全章が合格か要確認。素材待ちの章も残っているうちに入る）。"""
        return all(chapter.status != "todo" for chapter in self.chapters)

    def next_todo(self) -> ChapterProgress | None:
        """次に書く章。素材待ちの章は飛ばす。"""
        return next(
            (
                chapter
                for chapter in self.chapters
                if chapter.status == "todo" and not chapter.waiting_for
            ),
            None,
        )

    def counts(self) -> dict[str, int]:
        counts = dict.fromkeys(STATUS_LABELS, 0)
        for chapter in self.chapters:
            counts[chapter.status] += 1
        return counts

    def waiting_count(self) -> int:
        """素材待ちの章の数（これからの章に含まれる）。"""
        return sum(
            1 for chapter in self.chapters if chapter.status == "todo" and chapter.waiting_for
        )
