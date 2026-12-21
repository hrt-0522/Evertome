# 依存とライセンス

Evertome が使っている部品・書体・外のサービスと、そのライセンスと注意点です。道具そのものは MIT ライセンスです（[LICENSE](../../LICENSE)、[ADR 0043](../adr/0043-mit-license.md)）。バージョンの正本は uv.lock（Python）と clients/web/package-lock.json（画面）で、ここには主なものだけを載せます。

## 1. 一覧の作り方

依存のライセンスは、CI の Python のジョブが許す一覧（MIT・BSD・Apache-2.0・ISC・PSF・MPL-2.0・OFL-1.1 など）と照らし、外れたものやライセンスが分からないものがあれば落とします（`uv run python scripts/check_licenses.py`。#276）。使ってよいと決めた例外は、理由と一緒にスクリプトの `EXCEPTIONS` に書きます。

依存を足した・上げたときは、次で全部を見て、下の表と 4 節の注意に当たるものがないか確かめます。

```bash
# Python（uv.lock のとおりに入れた環境の全部）
uv run --with pip-licenses pip-licenses --from=mixed --format=markdown

# 画面（本番に入るものだけ。先に cd clients/web && npm ci）
cd clients/web && npx --yes license-checker-rseidelsohn@4 --production --summary
```

## 2. Python

### 2.1 動かすのに要るもの（pyproject.toml の dependencies）

| 部品 | 使い道 | ライセンス |
| --- | --- | --- |
| anthropic | 専用 OAuth での Claude のモデル一覧 | Apache-2.0 |
| openai-codex・openai-codex-cli-bin | Codex のモデル一覧と実行環境 | Apache-2.0 |
| claude-agent-sdk | エージェントのセッション（generation/adapters/claude） | MIT。ただし同梱の Claude Code 本体（`_bundled/claude`）は別の利用条件（4 節） |
| fastapi（starlette） | 画面のサーバーと API | MIT（starlette は BSD-3-Clause） |
| uvicorn | サーバーを動かす | BSD-3-Clause |
| pydantic | API の型、ファイルの形 | MIT |
| playwright | 図と画面のスクリーンショット、画面のテスト | Apache-2.0。動かすときに Chromium を落とす（4 節） |
| pypdf | 要件の資料（PDF）を読む | BSD-3-Clause |
| duckdb | 観測と評価の記録のファイル（JSON Lines）を、取り込まずにその場で SQL で読む（observability/adapters/duckdb_queries.py。ADR 0092） | MIT |
| authlib（joserfc） | ID 提供元のアクセストークン（JWT）の署名・発行元・宛先・期限を確かめる（generation/adapters/auth/oidc.py。ADR 0044） | BSD-3-Clause |
| pytailwindcss | 本のサイトの CSS を作る Tailwind CSS の CLI（v3.4.17）を落として動かす | MIT（Tailwind CSS も MIT） |

入れた環境の全体（間接の依存を含む）は MIT・BSD・Apache-2.0・PSF-2.0 だけで、例外は certifi（MPL-2.0。手を入れずに使うだけなので配布に差し支えない）です。

### 2.2 開発だけで使うもの（dependency-groups の dev と build-system）

| 部品 | 使い道 | ライセンス |
| --- | --- | --- |
| pytest・pytest-asyncio | テスト | MIT・Apache-2.0 |
| httpx | API のテストのクライアント | BSD-3-Clause |
| ruff | 書き方と整形 | MIT |
| pyright | 型の検査 | MIT |
| import-linter | 層の向きの検査 | BSD-2-Clause |
| axe-playwright-python | 画面のテストで使う axe-core の本体（同梱の `axe.min.js` だけを使う。#370） | MIT（LICENSE のファイル。メタデータには書いていないので、ライセンスの検査の例外に入れた）。中の axe-core は MPL-2.0 |
| hatchling（build-system） | パッケージを組む | MIT |

## 3. 画面（clients/web/）

### 3.1 ビルドした画面に入るもの（dependencies）

| 部品 | 使い道 | ライセンス |
| --- | --- | --- |
| react・react-dom | 画面の部品 | MIT |
| @xyflow/react・@dagrejs/dagre | グラフ（ワークフロー）の図と並べ方 | MIT |
| recharts | グラフ（数字） | MIT |
| react-markdown・remark-gfm | Markdown の表示 | MIT |
| mermaid | ユーザーガイドの図（開いたときだけ読み込む。ADR 0089）。11 系にとどめる（12 系は EPL-2.0 の elkjs を引き込む）。中で使う khroma は LICENSE のファイルが MIT で、メタデータに書いていないので、ライセンスの検査の例外に入れた。中で使う katex は、npm audit の指摘（GHSA-238p-pmpm-9mq7）を避けるため package.json の overrides で 0.19 以降にした | MIT |
| lucide-react | アイコン | ISC |
| @tanstack/react-router | 画面の場所（パスの URL。ADR 0048・0049） | MIT |
| @tanstack/react-query・openapi-fetch | データの取得と控え、型付きの API の呼び出し（ADR 0049・0050） | MIT |
| @tanstack/react-table | 一覧の表の並べ替え・絞り込み（ADR 0053） | MIT |
| @base-ui/react | 基本の部品の中身（ダイアログ・タブなど。shadcn/ui の Base UI 版、ADR 0051） | MIT |
| class-variance-authority・cn | 部品の見た目の出し分けとクラスのまとめ（shadcn/ui の決まり。cn は clsx＋tailwind-merge の代わり、ADR 0077） | Apache-2.0・MIT |
| @fontsource-variable/inter・jetbrains-mono・noto-sans-jp | 画面の書体 | OFL-1.1 |

間接の依存を含め、本番に入るものは MIT・ISC・BSD-3-Clause と、書体の OFL-1.1、class-variance-authority の Apache-2.0、isbot（TanStack Router が使う）の Unlicense だけです（package-lock.json で数えた）。どれも MIT の道具に入れてよいライセンスです（Apache-2.0 は、配るときに著作権の表示とライセンスの文を残す）。

### 3.2 開発だけで使うもの（devDependencies）

vite・@vitejs/plugin-react・tailwindcss・@tailwindcss/vite・prettier・prettier-plugin-tailwindcss・oxlint（MIT）、typescript（Apache-2.0）。間接の依存に MPL-2.0 のもの（CSS の処理系）がありますが、ビルドに使うだけで画面には入りません。

## 4. 書体・外の道具・外のサービス

| もの | 使い道 | 条件と注意 |
| --- | --- | --- |
| Noto Sans JP（可変ウェイト） | 本のサイトの書体。generation/adapters/rendering/theme/fonts/ に同梱し、site/assets/fonts/ に写す | SIL Open Font License 1.1（同梱の LICENSE）。本と一緒に配ってよい。書体だけを売るのは不可 |
| Inter・JetBrains Mono・Noto Sans JP（可変ウェイト） | 画面の書体。@fontsource-variable の 3 つを clients/web/ の依存に入れ、ビルドした画面に同梱する（外のサーバーにはつながない。#275） | SIL Open Font License 1.1 |
| Claude Code 本体 | claude-agent-sdk が同梱し、エージェントを動かす | オープンソースではなく、Anthropic の利用条件に従う。サブスクのログインは個人の利用だけ（[ADR 0009](../adr/0009-personal-use-subscription.md)）。配る版では各自の API キー（[ADR 0031](../adr/0031-separate-app-login.md)） |
| Chromium | Playwright が落として使う | BSD-3-Clause ほか（Chromium のライセンス一式）。本には入らない |
| git | 本のバージョンの記録・控え・公開 | GPL-2.0。別のプログラムとして呼ぶだけ |
| GitHub | 本の控えと公開用のリポジトリ（非公開） | GitHub の利用規約 |
| Cloudflare Pages | 本のサイトの公開 | Cloudflare の利用規約 |
| Tailscale | 外から画面を開く | Tailscale の利用規約。道具からは呼ばない |

## 5. 未決

なし。
