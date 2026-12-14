# Evertome

（旧名 Textbook Creator。2026-12-12 に名前を変えた。[ADR 0075](docs/adr/0075-rename-to-evertome.md)）

要件書から、計画・執筆・仕上げ・修正までをエージェントのループで回して、本のような長くて正確な文書（教科書・資格対策本など）を作り、直し続ける道具。

> **In English:** Evertome turns a requirements document into a long, accurate document such as a textbook or a certification guide, and keeps revising it. Claude agents plan the book, write each chapter, and review it for content, sources and mechanical checks, rewriting until it passes; a final pass aligns terms and style across chapters, and revisions keep flowing after that. A small home-grown graph engine runs the loop, resumes from checkpoints and waits out rate limits, and records OpenTelemetry traces. The UI and docs are in Japanese.

![本の概要の画面。要件定義から仕上げまでが済み、修正のフェーズを待っている](src/evertome/manual/images/overview.png)

## 目次

- [概要](#概要)
- [動く環境](#動く環境)
- [試す（エージェントを呼ばない）](#試すエージェントを呼ばない)
- [インストール](#インストール)
- [使い方](#使い方)
- [コマンド](#コマンド)
- [ドキュメント](#ドキュメント)
- [フォルダの構成](#フォルダの構成)
- [開発](#開発)

## 概要

あなたは画面でエージェントと対話して要件書を作り、あとは要所で判断するだけです。

章立て・執筆・検査・直しは、エージェントのループが人の見ていないところで進めます。

| フェーズ | エージェントがすること | あなたがすること |
|---|---|---|
| 1. 要件定義 | 質問をして、要件書を作る | 答えて「作る」を押す |
| 2. 計画 | 構成と細分化を決め、計画レビューで固めて設計書を確定する | 設計書を読む |
| 3. 実行 | 章ごとに執筆し、内容の検査・出典の検査・機械の検査に合格するまで直す | 求められたら素材を置く |
| 4. 仕上げ | 部ごと・全体のレビューで、表記・用語・言い回し・図をそろえ、章をまたぐ食い違いを修正項目にする | 何もしない（報告は読める） |
| 5. 修正 | 採用した修正項目を、直すループで 1 件ずつ直す | 修正項目を足す（チャット欄でも）。候補を採用・見送りする |

```mermaid
flowchart LR
    you(["あなた"])
    req["要件定義の役<br/>質問して要件書を作る"]
    plan["計画の役<br/>章立てと設計書"]
    planrev{"計画レビューの役"}
    writer["執筆の役<br/>章を書く"]
    checks{"検査の役<br/>内容・出典・機械の検査"}
    finish["仕上げの役<br/>表記・用語・章をまたぐ食い違い"]
    fixer["直す役<br/>修正項目を 1 件ずつ"]
    fixcheck{"検査の役"}

    you -- 答える --> req --> plan --> planrev
    planrev -- 直す --> plan
    planrev -- 確定 --> writer --> checks
    checks -- 不合格：直す --> writer
    checks -- 全部の章が合格 --> finish --> fixer --> fixcheck
    fixcheck -- 不合格：直す --> fixer
    fixcheck -- 合格：次の項目 --> fixer
    you -. 修正項目を足す .-> fixer
```

計画・執筆・修正は、それぞれ「作る役」と「確かめる役」のループです。上限まで不合格の章は脇に置いて、ほかの章を進めます。

ほかに、次のことをします。

- 本全体でぶれてはいけないこと（用語・数値・名前・表記）を、決めごと台帳で全フェーズに守らせる
- 利用枠の上限に当たったら、戻る時刻まで待って続きから動かす
- 実行のトレース（どのエージェントが何をしたか、トークンと額）を画面で見られる

最初の分野は技術書です。法律・英語・数学などの分野は、あとから「分野の設定」として足していきます。

画面の右のチャット欄で、使い方を聞いたり、直したいところを修正項目の案にしたりできます。


## 動く環境

- **macOS**：画面のサーバーを launchd で常駐させ、ループが動いている間は caffeinate で眠らせない
- **Python 3.12 以上**と [uv](https://docs.astral.sh/uv/)
- **アプリ専用のログイン**：エージェントは Claude Agent SDK で動き、Claude のプラン（サブスクリプション）の利用枠を使う。ログインはターミナルの claude とは分けてあり、`claude setup-token` で作った長期トークンを画面（本の一覧の「アプリのログイン」）で入れる。エージェントはアプリ専用の設定の置き場所（`CLAUDE_CONFIG_DIR`）で動くので、ターミナルの claude のログインには触れない
- **ログインの使い分け**：プランのトークンで動かすのは、本人が自分のプランで自分のために使うときだけ。Anthropic の決まりでは、ほかの人に配る道具で claude.ai のログインを使わせてはいけない（[Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)）。ほかの人が使うなら、各自の API キー（従量課金）が前提になる。今の道具は API キーで動かす道をまだ持たない（[制約 C-01・C-02](docs/product/constraints.md)、[ADR 0031](docs/adr/0031-separate-app-login.md)）。試すだけなら、エージェントを呼ばない「作り物で動かす」が使える
- **Node.js**：画面を作り直すときだけ要る。ビルドした画面は git に入れておらず、サーバーが起動するときに Release から受け取る（`uv run evertome web install` でも入る。[ADR 0090](docs/adr/0090-web-build-out-of-git.md)）

## 試す（エージェントを呼ばない）

launchd も Claude のログインも要りません。利用枠を使わずに、画面と流れを確かめられます。

```bash
git clone https://github.com/hrt-0522/evertome.git
cd evertome
uv sync
uv run evertome serve --with-worker
```

http://127.0.0.1:8765 を開き、「新しい本」で「作り物で動かす」を選びます。手順は [チュートリアル](src/evertome/manual/getting-started/tutorial.md) にあります。`--with-worker` は、要件定義の返事などを動かすワーカーをサーバーの中で一緒に動かす指定です（これがないと、要件定義の答えが返ってきません）。

## インストール

リポジトリを clone して、依存を入れます。

```bash
git clone https://github.com/hrt-0522/evertome.git
cd evertome
uv sync
```

画面のサーバーと、仕事（要件定義の返事や公開など）を動かすワーカーを launchd で常駐させる設定を書き、読み込みます。

```bash
uv run evertome launchd --write
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.server.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.worker.plist
```

図とページの書き出しに使う Tailwind の CLI と Chromium は、初回の書き出しで自動で入ります。

## 使い方

画面を開きます。ブックマークしておくと便利です。

```bash
open http://127.0.0.1:8765
```

1. 「新しい本」で本を作る
2. 要件定義でエージェントの質問に答え、「作る」を押す（計画が自動で始まる）
3. 計画 → 実行 → 仕上げ と、止まらずに続けて動く（設計書や報告は、動いているあいだに読める）
4. 仕上げが終わると、修正のフェーズに入る
5. 直したいところを修正項目にして、採用する

詳しい使い方は、アプリに同梱した [ユーザーガイド](src/evertome/manual/index.md) にあります。はじめての方は、[準備する](src/evertome/manual/getting-started/setup.md) → [チュートリアル](src/evertome/manual/getting-started/tutorial.md) → [本物の本を作る](src/evertome/manual/getting-started/first-book.md) の順に読みます。作業ごとの手順・しくみ・画面ごとの部品・トラブルシューティングもそこにあります。


> [!NOTE]
> `books/` は道具の git には入れません。本ごとに、本のフォルダの git で修正の履歴を記録し、本ごとの非公開リポジトリに控えを送ります（[バージョンの記録と変更の記録](src/evertome/manual/guides/versions.md)）。

## コマンド

どれも、clone したフォルダで動かします。ふだんは画面だけで足ります。

| コマンド | すること |
|---|---|
| `uv run evertome serve` | 画面のサーバーを手で動かす（launchd を使わないとき。`--with-worker` でワーカーも中で動かす） |
| `uv run evertome worker` | 仕事を動かすワーカーを手で動かす（launchd を使わないとき） |
| `uv run evertome serve --allow-host <名前>` | Tailscale の名前などでも開けるようにする（ほかの端末からのログインは ID 提供元に任せる作りで足す。#283） |
| `uv run evertome books` | 本の一覧を出す |
| `uv run evertome loop --book books/<本> check` | 次に動かすグラフを、動かす前に検査する（利用枠を使わない） |
| `uv run evertome chapter --book books/<本> ch01` | 1 章のページと図を書き出し、機械の検査をする |
| `launchctl kickstart -k gui/$(id -u)/local.evertome.server` | サーバーを再起動する（道具を更新したあと） |

ループのプロセスは、画面のサーバーが起こします。サーバーが落ちても、ループは別のプロセスで動き続けます。仕事（要件定義やチャットの返事・公開・控えなど）はワーカーのプロセスが動かすので、サーバーを再起動しても止まりません。

## ドキュメント

| ファイル | 中身 |
|---|---|
| [docs/product/requirements.md](docs/product/requirements.md) | 機能の要件（できることの全部と、それを満たす API の操作） |
| [docs/site/index.html](docs/site/index.html) | 設計資料のサイト（ブラウザで開く）：基本設計書・全体図と流れ・詳細設計（クラス図・シーケンス図・状態遷移図） |
| [src/evertome/manual/](src/evertome/manual/index.md) | ユーザーガイド（アプリに同梱。はじめに・チュートリアル・しくみ・作業ごとの手順・リファレンス・トラブルシューティング。チャット欄のエージェントが読むのはこれと本のフォルダだけ） |
| [docs/README.md](docs/README.md) | 開発の文書の目次と、鮮度の決まり（今を表すもの・記録・時点の見通し・進み具合） |
| [docs/design/](docs/design/overview.md) | 設計：フェーズ・受け渡すもの・決めごと台帳・モデル・画面 |
| [docs/architecture/](docs/architecture/layers.md) | コードの構成：層と依存の向き、どこに何を置くか、移行の進み具合 |
| [docs/adr/](docs/adr/README.md) | 決めたことの記録（ADR）：1 件 1 ファイル。状況・決定・理由・ほかの案・結果 |
| [docs/history.md](docs/history.md) | 変わってきた流れ（時間の順） |
| [GitHub Issue](https://github.com/hrt-0522/evertome/issues) | これからやること（残タスクは Issue だけで持つ） |
| [docs/product/roadmap/](docs/product/roadmap/README.md) | この先の長い計画：目指す形、12 段階と今の設計のつながり、進める順番、決めたこと・決めていないこと |
| [docs/development/contributing.md](docs/development/contributing.md) | 開発の約束：直すときの手順（Issue → ブランチ → テスト → PR）・コミットのメッセージ（Conventional Commits）・ブランチ名・PR・出す前に確かめること |

## フォルダの構成

```
evertome/
├── src/evertome/
│   ├── workflow/      グラフを止まらずに動かし、記録を残す（本も Claude も知らない）
│   │   ├── model/     グラフ・ノード・エッジ・役の型と、動かす前の検査
│   │   ├── runtime/   実行器、チェックポイント、再開、ロック、利用枠の待ち、ファイルの通知、実行の読み出し
│   │   └── tracing/   トレース（spans.jsonl）とその集計
│   ├── generation/    生成の基盤：要件書から本を作り、直し続ける（中は 3 層。ADR 0091）
│   │   ├── domain/        本の規則（本のフォルダの置き場所、設計書の形と検査、台帳、修正項目、振り分けの規則、ports）
│   │   ├── application/   ユースケース（今は技術書の作り方）
│   │   │   ├── phases/        フェーズのグラフ・役・指示（互いを import しない）
│   │   │   │   ├── requirements/  フェーズ 1：要件定義の対話、要件書の形と検査
│   │   │   │   ├── plan/          フェーズ 2：計画のグラフ・役・指示
│   │   │   │   ├── write/         フェーズ 3：実行のグラフ・役・指示・関門
│   │   │   │   ├── finish/        フェーズ 4：仕上げのグラフ・レビューの役・仕上げエージェント・報告
│   │   │   │   └── revise/        フェーズ 5：直すループ
│   │   │   ├── chat/          画面の右のチャット欄（使い方の説明役と、修正の聞き取り役）
│   │   │   ├── site/          ページを組む（左の目次・出典番号・付録の一覧）
│   │   │   ├── app.py         ループの組み立て（どのグラフを動かすか）
│   │   │   └── checks.py ほか  フェーズをまたいで使うもの（機械の検査、台帳と修正項目の手順、共通の指示と道具）
│   │   └── adapters/  外部とのつながり（内側の約束を実装する）
│   │       ├── claude/    Claude Agent SDK のセッション、フック、スキル、エージェントを動かす口、アプリ専用のログイン
│   │       ├── auth/      ID の提供元（OIDC）のトークンの確かめ
│   │       ├── storage/   本のフォルダの状態のファイルの読み書き、本の一覧（books/ の下のフォルダ）
│   │       ├── versioning/ 本のフォルダの git でバージョンを記録し、控えのリポジトリに送る
│   │       ├── documents/ 人が渡した文書を読める形にする（PDF の文字起こし）
│   │       ├── process/   ループのプロセスを起こし、生きているかを見る
│   │       ├── rendering/ ページの CSS（Tailwind）と図の PNG（Playwright）、テーマと書体
│   │       ├── fake/      作り物のセッションと書き出し（テストと、利用枠を使わない試し）
│   │       └── notify/    macOS の通知センター
│   ├── delivery/      配布の基盤：公開できる本のバージョンを公開の先へ出す（生成を知らない。ADR 0047）
│   ├── evaluation/    評価の基盤：道具が良くなったかを、ループの外から採点する（ADR 0038）
│   ├── observability/ 観測の基盤：実行の記録を読み、集計する（記録を作るのはエンジン。ADR 0091）
│   ├── contracts/     基盤どうしの約束の型（標準ライブラリと Pydantic だけを使う）
│   ├── manual/        アプリに同梱するユーザーガイド（Markdown。チャット欄のエージェントも読む）
│   ├── common/        どの層からも使う道具（壊れない書き込みなど）
│   └── entrypoints/   外からの入口
│       ├── api/           画面のサーバー（app.py：組み立てと画面の配信、routers/：画面の区切りごとの API、
│       │                  static/：Release から受け取ったビルドした画面。git に入れない）
│       ├── cli.py         evertome コマンド
│       ├── launchd.py     常駐させる launchd の設定
│       └── bootstrap.py   adapters を内側の約束に差し込む組み立て
├── clients/           クライアント（サーバーとは api/openapi.json だけでつなぐ。ADR 0093）
│   └── web/           画面のソース（React + TypeScript + Tailwind。ビルドは dist/、git に入れない）
├── tests/             src と同じ分け方のテスト
├── docs/              開発の文書（設計・コードの構成・開発の約束・ADR・経緯）と、site/（人が見る HTML の設計資料）。アプリからは読まない
├── books/             このアプリで作った本（1 冊 1 フォルダ。消した本は books/.trash/。道具の git には入れず、本ごとの git でバージョンを記録する）
└── logs/              画面のサーバーのログ（launchd で動かすとき）
```

基盤（生成・評価・観測・配布）が第一の分け方で、それぞれの中を層に分けます（ADR 0091）。生成の中はポートとアダプターの形で、依存の向きは entrypoints → generation/application → generation/domain・workflow → common の一方向です。内側（generation/application・generation/domain・workflow・common）と画面の API（entrypoints/api）は generation/adapters を知りません（移行中の例外は docs/architecture/migration.md）。generation/adapters は内側の約束だけを使います。生成・評価（evaluation）・観測（observability）・配布（delivery）の基盤は互いを import せず、約束の型（contracts）を通して話し、つなぐのは entrypoints だけです。フェーズ（generation/application/phases/ の下）どうしは互いを import しません。この向きは `uv run lint-imports`（CI でも動く）で検査します。詳しくは [docs/architecture/](docs/architecture/layers.md) にあります。

<details>
<summary>本のフォルダ（books/&lt;本&gt;/）の中身</summary>

| フォルダ | 中身 |
|---|---|
| `book.json` | 本の名前・作った日・作り物で動かすか |
| `requirements/` | 要件定義（会話、下書き、確定したバージョン、生ログ） |
| `design/` | 設計書（v001.json …）、決めきれなかったこと、計画レビュー |
| `manuscript/<章>/` | 原稿（draft.html：本文の HTML の断片、references.tsv：参考文献） |
| `figures/` | 図の元の HTML |
| `code/<章>/` | 章に載せるコード（実行しない。RUN_LOG.md に確かめ方） |
| `assets/<素材>/` | 人が置く素材（AWS の公式アイコンなど）。何を置くかは画面の「あなたがやること」に出る |
| `site/` | 書き出した本（ページ・CSS・図の PNG） |
| `write/` | 進み具合、決めごと台帳、台帳と矛盾した候補、周ごとの記録 |
| `finish/` | 仕上げの報告、人の確認の状態、レビューの記録、直した差分 |
| `revise/` | 修正項目と、直すループの周ごとの記録 |
| `chat/` | 右のチャット欄の会話とセッションの生ログ |
| `runs/` | ループの実行の記録（トレース、チェックポイント、loop.log）と、Start・Stop の状態 |
| `.git/`・`.gitignore` | バージョンの記録（区切りのたびに道具が記録する。#86） |

フォルダを開くのは、うまく動かないときに記録を確かめるときくらいです。

</details>

## 開発

変えたら、Python と画面の検査がどちらも通ることを確かめます。コミットのメッセージとブランチ名の書き方は [docs/development/contributing.md](docs/development/contributing.md) にあります。

Python（エンジン・本の作り方・サーバー）：

```bash
uv run pytest -q
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run lint-imports
uv run pyright
```

画面（clients/web/）：

```bash
cd clients/web
npm ci
npm run check
```

| コマンド（clients/web/ で） | すること |
|---|---|
| `npm run check` | 型（tsc）・書き方（oxlint）・整形（Prettier）をまとめて確かめる |
| `npm run format` | 整形する（Tailwind のクラスの並びもそろえる） |
| `npm run build` | 画面を作り直して `clients/web/dist` に置く（git には入れない。サーバーはこれがあれば配る） |
| `npm run dev` | 画面の開発用サーバー（http://127.0.0.1:5173。API は 8765 に送る） |
