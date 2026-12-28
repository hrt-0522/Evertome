"""本のフォルダの中の置き場所（1 冊 1 フォルダ。books/<本>/）。

ここは場所を決めるだけで、フォルダを読まない。ファイルの一覧や図の更新時刻を見るのは
adapters/storage/book_files.py（約束は domain/ports.py の BookFiles。#241）。

<本>/
  book.json          本の名前・作った日・作り物で動かすか
  requirements/      要件定義（会話、下書き、versions/ の確定したバージョン、sessions/ の生ログ）
  design/            計画フェーズの成果物
    outline.json     本の構成（部・章・用語・決まり）
    parts/<部>.json  部ごとの細分化（章の中の節・図・コード・合格の条件）
    reviews/         計画レビューの判定（周ごと）
    v001.json …      確定した設計書（バージョン）
    issues.md        決めきれなかったこと（止めずに仮定して進めた記録）
  manuscript/<章>/   実行フェーズの原稿（draft.html：本文の HTML の断片、
                     references.tsv：参考文献）。manuscript/index/ は表紙の本文（#80）
  figures/           図の元の HTML（fig-<章>-<図>_<名前>.html。1280×720。表紙の図は fig-00-…）
  assets/<素材>/     図で使う素材（AWS の公式アイコンなど。人が置く。README.md に使い方）
  code/<章>/         章に載せるコード（実行はしない。RUN_LOG.md に確かめ方を書く）
  site/              書き出した本（ページ・CSS・図の PNG）。成果物。手では直さない
                     book.json の site_frozen が true の本（ほかの道具で作って取り込んだ本）は、
                     site/ を書き出しで変えない。書き出しと機械の検査は write/site_preview/ に書く
  write/             実行フェーズの記録（ループのコードだけが書く）
    progress.json    章ごとの状態・試行・周・最後の結果
    ledger.json      決めごと台帳（ぶれてはいけないこと）
    conflicts.md     台帳と矛盾したので入れなかった候補（仕上げで人が見る）
    rounds/<章>/     周ごとの執筆の報告と 2 つの検査の判定、書く前の写し、差分
  finish/            仕上げフェーズ
    state.json       仕上げたか（completed。ここから修正のフェーズ）
    report.json      仕上げの報告（2 つのレビューの指摘、直したこと、機械の検査）
    before/          仕上げエージェントが直す前の写し。changes.diff は直した差分
  revise/            修正フェーズ
    items.json       修正項目（候補・採用・直した など。画面のサーバーとループのコードだけが書く）
    rounds/<項目>/   周ごとの直す役の報告と 2 つの検査の判定、直す前の写し、差分、直す前の機械の検査
  chat/              画面の右のチャット欄の会話（conversation.jsonl）とセッションの生ログ
  research/          見に行ったリンクの記録（#168。プログラムが生ログから作る）
    visits.jsonl     WebFetch・WebSearch の呼び出し 1 回で 1 行（いつ・どの役・どの章・結果）
    scanned.json     読んだ生ログとその大きさ（増えた分だけ読むための目印）
  .git/・.gitignore  バージョンの記録（区切りのたびに道具が記録する。
                     入れないものは domain/versioning.py）
  runs/              ループの実行の記録（トレース、チェックポイント、ログ）
    STOP             置くと、ノードの切れ目で止まる
    control.json     画面の Start・Stop の状態
  jobs/              仕事（裏で動く処理）の記録 <仕事>.json（#149）
    <仕事>/          要件定義・チャット欄の 1 回のやり取りのトレース（spans.jsonl・live.json。#376）
"""

from dataclasses import dataclass
from pathlib import Path

# 表紙の本文のページ ID（manuscript/index/。目次のページ site/index.html に載せる。#80）
COVER_ID = "index"


def is_appendix(page_id: str) -> bool:
    """付録のページか（appA など）。"""
    return page_id.startswith("app") and page_id[3:].isupper()


def figure_number(page_id: str) -> str:
    """図のファイル名に使うページの番号（fig-<番号>-<図>_…）。章は ID の 2 桁、表紙は 00。"""
    return "00" if page_id == COVER_ID else page_id[2:]


# 章のコードのフォルダで、本のコードとして扱わないもの：道具が作るキャッシュ・仮想環境・OS のメモ。
# 本に載せる設定（.github/ や .claude-plugin/ など、ドットで始まるもの）はコードとして扱う（#308）
TOOL_OUTPUT_NAMES = (
    "__pycache__",
    ".ruff_cache",
    ".pytest_cache",
    ".mypy_cache",
    ".venv",
    "node_modules",
    ".DS_Store",
)
TOOL_OUTPUT_SUFFIXES = (".pyc",)


def is_tool_output(relative: Path) -> bool:
    """code/ からの相対パスが、道具が作ったもの（本のコードではない）か。"""
    return (
        any(part in TOOL_OUTPUT_NAMES for part in relative.parts)
        or relative.suffix in TOOL_OUTPUT_SUFFIXES
    )


@dataclass(frozen=True)
class BookPaths:
    root: Path
    # 成果物（site/）を書き出しで変えない本か（book.json の site_frozen）。ほかの道具で作った本を
    # 取り込んだとき、その道具が作った site/ をそのまま成果物として残す。book.json を読むのは
    # 本を開く側（entrypoints/bootstrap.py の open_book と本の一覧）。ここでは読まない（#242）
    site_frozen: bool = False

    @property
    def meta_path(self) -> Path:
        return self.root / "book.json"

    @property
    def requirements_dir(self) -> Path:
        return self.root / "requirements"

    @property
    def jobs_dir(self) -> Path:
        """仕事（長い処理）の記録（#149）。"""
        return self.root / "jobs"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def state_lock_path(self) -> Path:
        """状態のファイル（台帳・修正項目・仕上げの状態・進み具合）を書き換えるときのロック。"""
        return self.root / ".state.lock"

    @property
    def stop_file(self) -> Path:
        return self.runs_dir / "STOP"

    @property
    def control_path(self) -> Path:
        return self.runs_dir / "control.json"

    @property
    def design_dir(self) -> Path:
        return self.root / "design"

    @property
    def outline_path(self) -> Path:
        return self.design_dir / "outline.json"

    @property
    def unfinished_plan_path(self) -> Path:
        return self.design_dir / "unfinished.json"

    def part_path(self, part_id: str) -> Path:
        return self.design_dir / "parts" / f"{part_id}.json"

    def review_path(self, round_number: int) -> Path:
        return self.design_dir / "reviews" / f"round-{round_number:02d}.json"

    @property
    def issues_path(self) -> Path:
        return self.design_dir / "issues.md"

    # ---- 実行フェーズ ----

    @property
    def manuscript_dir(self) -> Path:
        return self.root / "manuscript"

    def chapter_dir(self, chapter_id: str) -> Path:
        return self.manuscript_dir / chapter_id

    def draft_path(self, chapter_id: str) -> Path:
        return self.chapter_dir(chapter_id) / "draft.html"

    def references_path(self, chapter_id: str) -> Path:
        return self.chapter_dir(chapter_id) / "references.tsv"

    @property
    def figures_dir(self) -> Path:
        return self.root / "figures"

    @property
    def assets_dir(self) -> Path:
        return self.root / "assets"

    @property
    def code_dir(self) -> Path:
        return self.root / "code"

    @property
    def site_dir(self) -> Path:
        return self.root / "site"

    @property
    def build_dir(self) -> Path:
        """書き出し（ページ・CSS・図の PNG）を置く場所。ふだんは site/。"""
        return self.write_dir / "site_preview" if self.site_frozen else self.site_dir

    @property
    def images_dir(self) -> Path:
        return self.build_dir / "images"

    def page_path(self, chapter_id: str) -> Path:
        return self.build_dir / "chapters" / f"{chapter_id}.html"

    def built_page_path(self, page_id: str) -> Path:
        """書き出したページ。表紙の本文は目次のページ（index.html）に載る。"""
        return self.build_dir / "index.html" if page_id == COVER_ID else self.page_path(page_id)

    def published_page_path(self, chapter_id: str) -> Path:
        """成果物（site/）の章のページ。画面の「成果物」が開く。"""
        return self.site_dir / "chapters" / f"{chapter_id}.html"

    @property
    def stylesheet_path(self) -> Path:
        return self.build_dir / "assets" / "book.css"

    @property
    def write_dir(self) -> Path:
        return self.root / "write"

    @property
    def progress_path(self) -> Path:
        return self.write_dir / "progress.json"

    @property
    def ledger_path(self) -> Path:
        return self.write_dir / "ledger.json"

    @property
    def conflicts_path(self) -> Path:
        return self.write_dir / "conflicts.md"

    # ---- 仕上げフェーズ ----

    @property
    def finish_dir(self) -> Path:
        return self.root / "finish"

    @property
    def finish_state_path(self) -> Path:
        return self.finish_dir / "state.json"

    @property
    def finish_report_path(self) -> Path:
        return self.finish_dir / "report.json"

    # ---- チャット欄 ----

    @property
    def chat_dir(self) -> Path:
        return self.root / "chat"

    # ---- 見に行ったリンクの記録（#168） ----

    @property
    def research_dir(self) -> Path:
        return self.root / "research"

    @property
    def link_visits_path(self) -> Path:
        return self.research_dir / "visits.jsonl"

    @property
    def link_scan_path(self) -> Path:
        return self.research_dir / "scanned.json"

    # ---- コードの検証（#68） ----

    @property
    def verify_dir(self) -> Path:
        """コードの検証役の作業場所（動かすための環境・作り物・記録）。原稿ではない。"""
        return self.root / "verify"

    # ---- 修正フェーズ ----

    @property
    def revise_dir(self) -> Path:
        return self.root / "revise"

    @property
    def revision_items_path(self) -> Path:
        return self.revise_dir / "items.json"

    def revision_rounds_dir(self, item_id: str) -> Path:
        return self.revise_dir / "rounds" / item_id

    def rounds_dir(self, chapter_id: str) -> Path:
        return self.write_dir / "rounds" / chapter_id


# ---- 図の PNG（機械の検査と書き出しの両方が使う） ----


def figure_png(paths: BookPaths, source: Path) -> Path:
    return paths.images_dir / f"{source.stem}.png"
