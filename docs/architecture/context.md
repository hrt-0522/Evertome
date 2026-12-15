# 文脈と範囲

この文書は、道具（Evertome）と外とのつながりを表す（arc42 3 節）。今あるものと、これから作るもの（「これから」と書く）を分けて書く。つながりを足す・変える PR で一緒に直す。なぜそう決めたかは [adr/](../adr/README.md) にある。中の分け方は [layers.md](layers.md)、どこで動くかは配置の文書（#184）。

## 範囲

道具が持つのは、要件書から本を作り、直し続けるところまで。次のものは道具の外にあり、道具は決まった口でつながるだけにする。

- 文章を考える力（Claude のモデル）
- 本の控えと公開の置き場（GitHub、Cloudflare Pages）
- 調べ物の相手（Web のページ）
- 道具そのものの開発（GitHub の Issue・PR・CI）

## 外とのつながりの図

エージェント（書き手・検査役）が外とつながる口は、Claude Code の道具だけ。エージェントは GitHub や公開先を知らない。控えと公開は、道具のプログラムが決まった区切りで行う。

```mermaid
flowchart LR
    person(["本人<br>（ブラウザ）"])
    subgraph tc["Evertome（本人の Mac）"]
        server["画面のサーバー<br>（/api/v1）"]
        subgraph loop["本ごとのループ"]
            writer["書き手のエージェント"] -->|原稿| reviewers["検査役のエージェント"]
            reviewers -->|"不合格なら指摘"| writer
        end
        program["道具のプログラム<br>（控え・公開・通知・書き出し）"]
    end
    claude["Claude<br>（Anthropic、サブスクリプション）"]
    web["Web のページ・検索"]
    sandbox["閉じ込めた作業場<br>（pypi・npm だけ通す）"]
    backup["GitHub<br>本ごとの控えのリポジトリ"]
    site["GitHub の reading-room<br>→ Cloudflare Pages"]
    notify["macOS の通知センター"]
    person -->|"操作・要件定義の対話"| server
    server -->|"起こす・止める"| loop
    loop -->|"Agent SDK 経由で claude を動かす"| claude
    writer -->|"WebSearch・WebFetch"| web
    reviewers -->|"WebFetch で出典を開く"| web
    reviewers -->|"コード例を動かす"| sandbox
    program -->|"git push（区切りごと）"| backup
    program -->|"GitHub の API（公開のボタン）"| site
    program -->|"osascript"| notify
```

## 外部の一覧

| 外部 | 何を渡す | 何を受け取る | 使う場所（コード） | 失敗したら |
| --- | --- | --- | --- | --- |
| 本人（ブラウザの画面） | 状態・成果物・確認待ちの一覧 | 操作（Start・Stop など）、要件定義とチャットの言葉、置かれた資料、修正項目の採用 | `entrypoints/api/`、`clients/web/` | ― |
| Claude（Anthropic のモデル） | 役ごとの指示、本のフォルダのファイル（道具で読ませる） | 原稿・検査の結果・構造化した返答 | `generation/adapters/claude/`（Claude Agent SDK が `claude` を子プロセスで動かす） | 利用枠の上限は戻る時刻まで待って同じノードをやり直す（[never-stop](../design/never-stop.md)）。ログイン切れは試行に数えず「人の対応待ち」にし、10 分ごとに確かめ直す（[ADR 0031](../adr/0031-separate-app-login.md)）。モデルは下げない（[ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)） |
| Web のページと検索 | 検索語・URL（エージェントが WebSearch・WebFetch で呼ぶ） | 検索結果・ページの中身 | エージェントの道具（`generation/application/agents.py` などの道具の一覧）。記録は `research/visits.jsonl`（[link-visits](../design/link-visits.md)） | 開けないページは同じ公式のページを探し、それでも開けなければ「確認できなかった」とし、推測で支えない（執筆・検査の指示）。結果（開けた・転送・開けない など）は記録に残る |
| 閉じ込めた作業場（コードの検証役） | 本のサンプルコード | 動かした結果とログ（`verify/`） | `generation/application/agents.py` の `VERIFY_SANDBOX`（Claude Code の閉じ込め。Mac は Seatbelt） | 通信は pypi.org・files.pythonhosted.org・registry.npmjs.org と、本ごとに許したデータの置き場だけ。閉じ込めが使えなければ、外で動かさずに失敗する（`failIfUnavailable`）（[ADR 0026](../adr/0026-code-verifier-in-sandbox.md)） |
| GitHub（本ごとの控えのリポジトリ `book-<名前>`） | 本のフォルダの git の記録（区切りごと） | ― | `generation/adapters/versioning/`（git push と、リポジトリを作る gh） | 送れなくても本づくりは止めない。最後の失敗を `.git/textbook-creator-backup.json` に残し、画面に出す（[ADR 0030](../adr/0030-per-book-git-history.md)） |
| GitHub（reading-room）と Cloudflare Pages | 本のリリース（Release）と、出すものの一覧（テスト公開は preview、公開は main のブランチを Pages が組み立てる。[ADR 0106](../adr/0106-publish-through-github-api-to-pages.md)） | Cloudflare Pages の URL | `delivery/adapters/`（配布の基盤。[design/delivery.md](../design/delivery.md)） | 画面のボタンからだけ動く。失敗は画面に返し、本づくりには関わらない（[ADR 0028](../adr/0028-publish-on-cloudflare-pages.md)） |
| macOS の通知センター | 利用枠の長い待ち、続けて動けないとき など | ― | `generation/adapters/notify/`（osascript） | 通知の失敗では止めない。同じ内容を必ず `runs/notifications.jsonl` に残す |
| Tailwind の CLI・Chromium | 本の HTML・テーマ | CSS・画面写し・ページの検査の結果 | `generation/adapters/rendering/`（pytailwindcss、Playwright） | 初めて使うときに入れる。書き出しに失敗した章は機械の検査で落ちる |

開発のときだけのつながり（道具を作る側）：

| 外部 | 何に使う | 決まり |
| --- | --- | --- |
| GitHub（道具のリポジトリ） | Issue・PR・CI・自動マージ・毎日の見回り | [development/contributing.md](../development/contributing.md) |
| GitHub Actions | テスト・ruff・import-linter・文書の鮮度・PR の決まり | `.github/workflows/` |

## これからのつながり

ロードマップ（[product/roadmap/](../product/roadmap/README.md)）と ADR で決めていて、まだ作っていないもの。

| 外部 | 何に使う | 決めたところ |
| --- | --- | --- |
| OpenTelemetry Collector | 生成・評価・画面のサーバーの記録を OTLP で受け、日付ごとのファイルに書く | [ADR 0037](../adr/0037-otlp-and-contracts-first.md)、[observability](../design/observability.md) |
| トレースを探る既製の道具（推奨は Phoenix） | Collector から配ったトレースを自由に探る | [observability](../design/observability.md) |
| Tailscale | 外から画面を開く（EC2 に移したあと） | [ADR 0032](../adr/0032-roadmap-split-services.md)、ロードマップ 6.1 節 |
| AWS Systems Manager Parameter Store | サブスクリプションの長期トークンと GitHub のトークンを置く（EC2） | ロードマップ 5.1 節・6.1 節 |
| MCP の利用者（Claude Code など） | `/mcp`（Streamable HTTP）から本を作る操作をすべて行う | [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md)、[design/clients/](../design/clients/README.md) |
| 実験の資格 | 実験用の本も、本番と同じサブスクリプションの長期トークンで動かす。API キーは使わない（他社のモデルや API を直接呼ぶ実験に入るときに決め直す） | [ADR 0095](../adr/0095-experiments-on-subscription-token.md) |
| 読者のフィードバックと参考文献の確かめ直し | 月 1 回のバッチで取り込む | [product/vision.md](../product/vision.md)、[migration.md](migration.md) の PR 6 |

## 決まり

- エージェントが外とつながるのは、役ごとに許した Claude Code の道具だけ（役の設定 `Role` の道具の一覧と閉じ込め）。エージェントに GitHub・公開先・秘密を触らせない。
- 外部を呼ぶコードは `adapters/` に置き、内側には約束（Protocol）だけを置く（[layers.md](layers.md)）。
- 外部の失敗で本づくりのループを止めない。止まってよいのは本人の Stop と、設計で決めた人の確認だけ（[never-stop](../design/never-stop.md)）。
- 秘密（長期トークン）はアプリのフォルダの `login.json`（0600）に置き、`ANTHROPIC_API_KEY` は空にして渡す。本番で API キーを使わないため（[ADR 0031](../adr/0031-separate-app-login.md)）。

## 未決事項と推奨

| 未決 | 推奨 |
| --- | --- |
| 外部ごとの失敗の数（控えが送れない回数、WebFetch が開けない割合）を見るか | 観測の基盤を作るとき（[observability](../design/observability.md) の移り方 4）に、外部ごとの失敗をメトリクスにする。今は記録が散らばっていて、まとめて見られない |
| Web の取得を閉じ込めの外の道具に任せたままでよいか | 今は Claude Code の WebFetch に任せる。独自のハーネス（ロードマップの段階 8）に移るときに、取得の口を adapters に作り直す |
