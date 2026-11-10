# Textbook Creator

要件書を作れば、計画・執筆・仕上げをエージェントのループが自動で回して、教科書を作る道具。
最初の分野は技術（技術書）。法律・英語・数学などの分野は、あとから「分野の設定」として足していく。
画面は http://127.0.0.1:8765 （ブックマークして使う）。使い方は [docs/manual.md](docs/manual.md)（画面の写真つき）、エージェントの流れは [docs/workflow.pdf](docs/workflow.pdf)。

| フェーズ | すること | 人がすること | 状態 |
|---|---|---|---|
| 1. 要件定義 | 画面でエージェントと対話して、要件書を作る | 答えて「作る」を押す | できている |
| 2. 計画 | 構成と細分化を決め、計画レビューで固めて設計書を確定する | なし | できている |
| 3. 実行 | 章ごとに執筆 → 内容の検査と出典の検査 → 関門。合格するまで直す。図は HTML から PNG にする | 設計書を見て「実行を始める」 | できている |
| 4. 仕上げ | 部ごとの一貫性レビューと図のレビュー、全体を照らすレビュー。表記・用語・言い回し・図は仕上げエージェントが直す（ループなし） | 章をまたぐ食い違いの判断と、完成にするか章を戻すかの決定 | できている |
| 5. 修正 | 人の指摘・読者のフィードバック・機械の検査を修正項目にし、採用したものを直すループで直し続ける | 候補の採用・見送り、修正項目を足す | できている（チャット欄と読者のフィードバックはこれから） |

## フォルダ

```
textbook_creator/
├── src/textbook_creator/
│   ├── engine/        グラフを止まらずに動かし、記録を残す（ワークフローの形は決めない）
│   │   ├── model/     グラフ・ノード・エッジ・役の型と、動かす前の検査
│   │   ├── runtime/   実行器、チェックポイント、再開、ロック、利用枠の待ち、通知、実行の読み出し
│   │   ├── agents/    Agent SDK のセッション、フック、スキル、作り物のセッション
│   │   └── tracing/   トレース（spans.jsonl）とその集計
│   ├── book/          本の作り方（今は技術書）
│   │   ├── requirements/  フェーズ 1：要件定義の対話、要件書の形と検査
│   │   ├── plan/          フェーズ 2：計画のグラフ・役・指示・検査・設計書
│   │   ├── write/         フェーズ 3：実行のグラフ・役・指示・関門・機械の検査・台帳・ページと図の書き出し（theme/ は本の見た目）
│   │   ├── finish/        フェーズ 4：仕上げのグラフ・レビューの役・仕上げエージェント・報告・人の確認の状態
│   │   ├── revise/        フェーズ 5：修正項目（形・読み書き・状態の移り方）、機械の検査から候補を作る取り込み、直すループのグラフ・役・指示・関門
│   │   ├── library.py     本の一覧（books/ の下のフォルダ）
│   │   └── workspace.py   本のフォルダの中の置き場所
│   ├── server/        画面のサーバー（API、画面の配信、ループのプロセスの見張り）
│   │   └── static/    ビルドした画面（web/ から npm run build で作る）
│   └── cli.py         textbook コマンド
├── web/               画面のソース（React + TypeScript + Tailwind）
├── tests/             engine / server / book に分けたテスト
├── docs/              manual.md（画面の使い方。images/manual/ に写真）、handoff.md（決めたこと・次の作業）、design.md（フェーズ・受け渡し・決めごと）、workflow.html / workflow.pdf（エージェントの流れの図）
├── books/             このアプリで作った本（1 冊 1 フォルダ。git には入れない）
└── logs/              画面のサーバーのログ（launchd で動かすとき）
```

依存の向きは engine ← book ← server の一方向。engine は book も server も知らない。

### 本のフォルダ（books/<本>/）

```
book.json          本の名前・作った日・作り物で動かすか
requirements/      要件定義（会話、下書き、versions/ の確定した版、sessions/ の生ログ）
design/            設計書（v001.json …）、決めきれなかったこと（issues.md）、計画レビュー（reviews/）
manuscript/<章>/   原稿（draft.html：本文の HTML の断片、references.tsv：参考文献）
figures/           図の元の HTML（fig-<章>-<図>_<名前>.html）
code/<章>/         章に載せるコード（実行しない。RUN_LOG.md に確かめ方）
assets/<素材>/     人が置く素材（AWS の公式アイコンなど）。何をどこから取ってきて置くかは、計画のあとに画面の「あなたがやること」に出る。README.md を添えると執筆の指示に入る。図から ../assets/… で読む
site/              書き出した本（ページ・CSS・図の PNG）。画面の「成果物」から開く
write/             進み具合（progress.json）、決めごと台帳（ledger.json）、台帳と矛盾した候補（conflicts.md）、周ごとの報告・判定・差分（rounds/）
finish/            仕上げの報告（report.json）、人の確認の状態（state.json）、レビューの記録（reviews/）、直した差分（changes.diff）
revise/            修正項目（items.json）と、直すループの周ごとの記録（rounds/<項目>/）。画面の「修正」で見る・足す・採用する
runs/              ループの実行の記録（トレース、チェックポイント、loop.log）、STOP、画面の Start・Stop の状態
```

ふだんは画面だけで足りる。フォルダを開くのは、うまく動かないときに記録を確かめるときくらい。

## 動く環境

- macOS（画面のサーバーを launchd で常駐させ、ループの間は caffeinate で眠らせない）
- Python 3.12 以上と [uv](https://docs.astral.sh/uv/)
- Claude Code にログインしていること。エージェントは Claude Agent SDK で動き、その認証と Claude のプランの利用枠を使う（環境変数 `ANTHROPIC_API_KEY` があれば API の従量課金になる）
- Node.js（画面を作り直すときだけ。ビルドした画面は `src/textbook_creator/server/static` に入っている）

## はじめに

```bash
git clone https://github.com/hrt-0522/textbook-creator.git textbook_creator
cd textbook_creator
uv sync
```

画面のサーバーを launchd で常駐させる設定を書き、読み込んで、画面を開く。

```bash
uv run textbook launchd --write
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.textbook-creator.server.plist
open http://127.0.0.1:8765
```

## コマンド

どれも、このフォルダ（clone したところ）で動かす。

| コマンド | すること |
|---|---|
| `uv run textbook serve` | 画面のサーバーを手で動かす（launchd を使わないとき） |
| `uv run textbook books` | 本の一覧 |
| `uv run textbook loop --book books/<本> check` | 次に動かすグラフの、動かす前の検査（利用枠を使わない） |
| `uv run textbook chapter --book books/<本> ch01` | 1 章のページと図を書き出し、機械の検査をする（執筆も使う） |
| `launchctl kickstart -k gui/$(id -u)/local.textbook-creator.server` | サーバーを再起動する（道具を更新したあと） |

ループのプロセスは画面のサーバーが起こす（Start・「作る」）。サーバーが落ちても、ループは別のプロセスで動き続ける。
計画は要件定義の「作る」で始まる。実行は、設計書を読んでから画面の「実行を始める」で始める（計画が終わっても自動では始めない）。
図とページの書き出しに使う Tailwind の CLI と Chromium は、初回の書き出しで自動で入る。
books/ は git に入れないので、本の控えは別にとる。

## 開発

変えたら、次の 2 つが通ることを確かめる。

Python（エンジン・本の作り方・サーバー）：テスト、検査（ruff check）、整形（ruff format）。

```bash
uv run pytest -q
uv run ruff check src tests && uv run ruff format --check src tests
```

画面（web/）：型の検査（tsc）、書き方の検査（oxlint）、整形（Prettier）。

```bash
cd web
npm ci
npm run check
```

| コマンド（web/ で） | すること |
|---|---|
| `npm run check` | 型・書き方・整形をまとめて確かめる |
| `npm run format` | 整形する（Tailwind のクラスの並びも揃える） |
| `npm run build` | 画面を作り直して `src/textbook_creator/server/static` に置く |
| `npm run dev` | 画面の開発用サーバー（http://127.0.0.1:5173、API は 8765 に送る） |

作り物で動かす本（新しい本で「作り物で動かす」）は、Agent SDK を呼ばずに画面と流れだけを試せる。
