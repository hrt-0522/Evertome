# 自作と既製の対比

この文書は、道具の部分ごとに「外の定番（デファクト）のライブラリで作るならこれ」と「うちは自作か既製か」を並べたもので、今を表す。部品を替えた・自作したら、同じ PR で直す。なぜそう決めたかは各行の ADR にある。

## 線の引き方

[ADR 0046](../adr/0046-keep-own-workflow-engine.md) の決まりを、エンジン以外の部分にも当てる。

1. **約束（データの形・つなぎ方）は標準に合わせる**：記録は OpenTelemetry、API は OpenAPI と Problem Details。自作の部品でも、外から見える形は標準にする。
2. **間違えると危ないもの・自作の学びが少ないものは外に任せる**：ログイン、トークンの確かめ、トレースを探る画面。
3. **中の仕組みは、学びになるなら自作してよい**：エンジンなど。

自作した部品は、ライブラリにできる形（本のことを知らない、使う口が決まっている）で 1 か所に置く。同じ役目をあちこちで作り直さない（[layers.md](layers.md)）。

## 対比表

「区分」は、既製＝外のものをそのまま使う、自作＝自分で書いた、薄い包み＝外の道具を呼ぶ口だけ自分で書いた。

### 本づくりの中心

| 部分 | 定番で作るなら | うち | 区分 | 線（上の 1〜3） | 決めたところ |
| --- | --- | --- | --- | --- | --- |
| ワークフローのエンジン（グラフ・続きから動く・利用枠を待つ・Stop） | LangGraph、Temporal・DBOS | graphloop（`workflow/`、約 1,800 行） | 自作 | 3 | [0008](../adr/0008-graph-engine-with-otel.md)・[0046](../adr/0046-keep-own-workflow-engine.md) |
| エージェントの実行（セッション・道具・フック） | Claude Agent SDK、OpenAI Agents SDK、Pydantic AI | Claude Agent SDK（`generation/adapters/claude/`） | 既製 | ― | [0007](../adr/0007-move-to-agent-sdk.md) |
| 構造化した出力の型 | Pydantic、Instructor | Pydantic の JSON Schema を SDK に渡す | 既製 | 1 | [0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| 役への指示の組み立て | Jinja2、LangChain の PromptTemplate | Python の文字列（`generation/application/prompts.py`・各フェーズの `prompts.py`） | 自作 | 3 | ― |
| 役の定義（道具・書けない場所・出力の形） | LangGraph のノード、CrewAI の Agent | `workflow.Role` と各フェーズの `roles.py` | 自作 | 3 | [0005](../adr/0005-separate-writer-and-reviewer-processes.md) |
| 関門（合否） | LangGraph の条件付きの辺 | 関数（`gate` など） | 自作 | 3 | [0014](../adr/0014-deterministic-in-code.md)・[0038](../adr/0038-split-gate-and-external-grading.md) |
| 利用枠が戻るまで待つ・試し直す | tenacity、backoff | `workflow/runtime/limits.py`・`generation/application/retries.py` | 自作 | 3 | [0015](../adr/0015-never-stop-the-loop.md) |
| 決めごと台帳・参考文献・見に行ったリンク | ベクトル DB と RAG、LlamaIndex | 本のフォルダのファイル（毎回全部を見せる） | 自作 | 3 | [0013](../adr/0013-decision-ledger.md)・[0036](../adr/0036-knowledge-contract-inside-generation.md) |

### 観測と評価

| 部分 | 定番で作るなら | うち | 区分 | 線 | 決めたところ |
| --- | --- | --- | --- | --- | --- |
| トレースの記録 | OpenTelemetry SDK＋OTLP＋Collector | `workflow/tracing/tracer.py`（名前は OpenTelemetry の GenAI の決まり、書き先は spans.jsonl）。これから OpenTelemetry SDK と OTLP に移す | 自作（移す予定） | 1 | [0008](../adr/0008-graph-engine-with-otel.md)・[0037](../adr/0037-otlp-and-contracts-first.md) |
| メトリクス | OpenTelemetry のメトリクス、Prometheus | spans.jsonl を画面を開くたびに集計（`observability/domain/aggregation.py`） | 自作 | 1 | [design/observability.md](../design/observability.md) |
| トレースを探る画面 | Phoenix、Langfuse、Jaeger | 画面の「実行」（自作）。これから Phoenix を手元で | 自作→既製 | 2 | [0037](../adr/0037-otlp-and-contracts-first.md) |
| 外からの採点（道具が良くなったか） | Inspect、promptfoo、Phoenix の評価 | まだ作っていない（設計だけ） | ― | ― | [0038](../adr/0038-split-gate-and-external-grading.md)・[design/evaluation.md](../design/evaluation.md) |

### API と入口

| 部分 | 定番で作るなら | うち | 区分 | 線 | 決めたところ |
| --- | --- | --- | --- | --- | --- |
| API | FastAPI＋Pydantic＋OpenAPI 3.1 | 同じ（`entrypoints/api/`） | 既製 | 1 | [0034](../adr/0034-one-typed-api-for-all-entrypoints.md)・[design/api.md](../design/api.md) |
| 誤りの形 | Problem Details（RFC 9457） | 同じ（`entrypoints/api/problems.py`） | 既製の形 | 1 | [design/api.md](../design/api.md) |
| 読んだあとに直されたかの確かめ | ETag と If-Match（HTTP の決まり） | 同じ形を `generation/application/etags.py` で | 自作（形は標準） | 1 | [design/api.md](../design/api.md) |
| API の約束の検査 | Schemathesis、Spectral、oasdiff | 同じ | 既製 | 1 | [development/testing.md](../development/testing.md) |
| 変化の知らせ | Server-Sent Events（sse-starlette）、WebSocket | Server-Sent Events を自作のイベント列で（`generation/application/events.py`） | 自作（形は標準） | 1・3 | [design/api.md](../design/api.md) |
| 裏の仕事（202 で受け付けて裏で動かす） | Celery、arq、Dramatiq | 本の置き場のファイルの列（`generation/adapters/storage/job_queue.py`）と、別のプロセスのワーカー（`evertome worker`。`generation/application/jobs.py`）。記録は本のフォルダ（ADR 0079）。大きな規模では列の口（`JobQueue`）のうしろを仲立ちに替える | 自作 | 3 | [design/api.md](../design/api.md) |
| ログイン（ID の提供元） | Auth0、Google（OIDC） | Auth0 | 既製（外に任せる） | 2 | [0044](../adr/0044-sso-with-external-identity-provider.md)・[0045](../adr/0045-auth0-configured-with-terraform.md) |
| トークンの確かめ | authlib、PyJWT | authlib（`generation/adapters/auth/oidc.py`） | 既製 | 2 | [0044](../adr/0044-sso-with-external-identity-provider.md) |
| ID 提供元の設定 | Terraform | Terraform（`infra/auth0/`） | 既製 | 2 | [0045](../adr/0045-auth0-configured-with-terraform.md) |
| 画面の土台 | React＋Vite＋Tailwind CSS | 同じ（`clients/web/`） | 既製 | 1 | [design/ui.md](../design/ui.md) |
| 画面の API の型 | openapi-typescript＋openapi-fetch | openapi-typescript（`schema.d.ts`）と openapi-fetch（`api/http.ts`）。手書きの型はない（`models.ts` は名前を付けるだけ） | 既製 | 1 | [0049](../adr/0049-standard-web-foundation-libraries.md) |
| 画面のデータの取得と控え | TanStack Query、SWR | TanStack Query（`api/hooks.ts`・`api/queries.ts`）。知らせから控えへの対応は自作の表。実行のスパンの追記だけは自作（`useRunData`） | 既製 | 2 | [0049](../adr/0049-standard-web-foundation-libraries.md) |
| 画面の場所 | TanStack Router、React Router | TanStack Router とパスの URL（`clients/web/src/routes.tsx`。#353） | 既製 | 2 | [0049](../adr/0049-standard-web-foundation-libraries.md)・[0048](../adr/0048-two-level-navigation-and-path-urls.md) |
| 画面の言葉（多言語化） | react-i18next、FormatJS（react-intl） | react-i18next（`clients/web/src/i18n/`）。辞書は言語ごとの TypeScript で、形を型でそろえる | 既製 | 2 | [0074](../adr/0074-react-i18next-with-typed-dictionaries.md) |
| 画面の部品と表 | shadcn/ui（Base UI）、TanStack Table | shadcn/ui（Base UI 版を `components/ui/` に手元に持つ）と見た目の決まり（`styles.css`）。一覧の表は TanStack Table（`components/ui/DataTable.tsx`） | 既製 | 2 | [0049](../adr/0049-standard-web-foundation-libraries.md)・[0051](../adr/0051-design-tokens-and-shadcn-kit.md)・[0053](../adr/0053-data-table-on-tanstack-table.md) |
| 画面の見やすさの検査（アクセシビリティ） | axe-core（Deque） | 同じ。部品のテストは jsdom の上の axe-core（`clients/web/src/test/axe.ts`）、画面のテストは開発用の依存 axe-playwright-python に入った axe-core（`test_screen_narrow_and_axe.py`） | 既製 | ― | [0052](../adr/0052-narrow-screen-drawer-and-contrast.md) |
| 図とグラフ | React Flow、Recharts | 同じ | 既製 | 1 | [design/ui.md](../design/ui.md) |
| 本の見せ方（ループの図・トレースの読み方） | ― | 自作 | 自作 | 3 | [0049](../adr/0049-standard-web-foundation-libraries.md) |
| コマンド | Typer、Click | 標準ライブラリの argparse（`entrypoints/cli.py`） | 既製（標準ライブラリ） | ― | ― |

### 保存・プロセス・本の書き出し

| 部分 | 定番で作るなら | うち | 区分 | 線 | 決めたところ |
| --- | --- | --- | --- | --- | --- |
| 状態の保存 | SQLite・PostgreSQL＋SQLAlchemy | JSON のファイルを壊れない書き方で（`common/files.py`）、置き場ごとに Repository（`generation/domain/ports.py`・`generation/adapters/storage/`） | 自作 | 3 | [0030](../adr/0030-per-book-git-history.md)・[design/data.md](../design/data.md) |
| ファイルのロック | filelock、portalocker | fcntl の flock（`common/file_lock.py`）と、プロセス番号のファイル（`workflow/runtime/lock.py`） | 自作 | 3 | ― |
| ループのプロセスの見張り・起こし直し | systemd、supervisord | launchd で常駐し、本ごとのループは自作の見張り（`generation/application/supervisor.py`） | 既製＋自作 | 3 | [0017](../adr/0017-ui-driven-resident-server.md) |
| 本のバージョン | GitPython、dulwich | git のコマンドを呼ぶ（`generation/adapters/versioning/git_versioning.py`） | 薄い包み | ― | [0030](../adr/0030-per-book-git-history.md) |
| 控えのリポジトリを作る | PyGithub、GitHub の REST | gh のコマンドを呼ぶ | 薄い包み | ― | [0030](../adr/0030-per-book-git-history.md) |
| 本のサイトの組版 | Sphinx、MkDocs、Quarto、Astro | 自作の組版（`generation/application/site/`）＋Tailwind CSS | 自作 | 3 | [0020](../adr/0020-book-site-html-tailwind.md) |
| 図と画面の写し・ページの検査 | Playwright | 同じ | 既製 | ― | [0020](../adr/0020-book-site-html-tailwind.md) |
| 本の公開 | Cloudflare Pages、GitHub Pages | Cloudflare Pages | 既製 | 2 | [0028](../adr/0028-publish-on-cloudflare-pages.md) |
| コード例を閉じ込めて動かす | Docker、E2B | Claude Code の閉じ込め（Mac は Seatbelt、Linux は bubblewrap） | 既製 | 2 | [0026](../adr/0026-code-verifier-in-sandbox.md) |
| 人への知らせ | Apprise、ntfy | macOS の通知（osascript）＋ファイルに残す | 薄い包み | ― | [design/never-stop.md](../design/never-stop.md) |

### 開発の道具

| 部分 | 定番で作るなら | うち | 区分 | 線 | 決めたところ |
| --- | --- | --- | --- | --- | --- |
| 層の向きの検査 | import-linter | 同じ | 既製 | ― | [0022](../adr/0022-clean-architecture-import-linter.md) |
| 書き方・型の検査 | ruff、pyright | 同じ | 既製 | ― | [development/contributing.md](../development/contributing.md) |
| 自動マージの列 | GitHub のマージキュー、Mergify | 自作の列（`scripts/automerge_queue.py`）。マージキューは個人の非公開リポジトリで使えない。main の保護は GitHub のルールセット（定番）に任せる（[0067](../adr/0067-protect-main-with-ruleset.md)） | 自作 | 3 | [0027](../adr/0027-automerge-with-actions.md)・[0041](../adr/0041-serial-automerge-queue.md) |
| バージョンとリリース | release-please、semantic-release | コミットの種類からタグと GitHub Release を作る（#237） | ― | ― | [0042](../adr/0042-semver-tags-and-github-releases.md) |

## 自作の部品の中の重複

自作した部品のうち、同じ役目を何か所かで作り直していたものは、共通の部品にまとめる。

| 重複 | Issue |
| --- | --- |
| フェーズの役で作り直している部品（設計書の取り出し・出力の形の検査・台帳の文章・役の既定値・検査役の書けない場所・計画のエラーの数え方） | #305 |
| 本の設定（book.json）を型を通さずに 15 か所ほどで読み書きしている | #306 |
| 2 か所にある小さな部品（時刻・文字の切り詰め・章の ID・API の数の型） | #307 |
| 「章のコードとみなすファイル」の決まりが、検証と付録で食い違う | #308 |

## 見直しの条件

- エンジン・状態の保存・ロック・裏の仕事は、並列のノードや複数の機械にまたがる実行が要るようになったら見直す（[0046](../adr/0046-keep-own-workflow-engine.md) の条件）。まず続きの印と仕事の列の置き場を、既製のもの（Temporal・DBOS・PostgreSQL など）に替える形を比べる。
- トレースの記録は、OpenTelemetry SDK と OTLP に移す（[0037](../adr/0037-otlp-and-contracts-first.md)）。
