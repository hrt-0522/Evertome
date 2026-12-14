# データの形（books/ と runs/）

この文書は、今の設計を表す。コードを変えた PR で一緒に直す。知識（台帳・出典・見に行ったリンク）の置き場所をなぜこう決めたかは [ADR 0036](../adr/0036-knowledge-contract-inside-generation.md)。

道具が扱うデータは、すべて本のフォルダ（`books/<本>/`）の中のファイルにある。データベースはない。この文書は、ファイルごとに「形・書く側・読む側・バージョン・バージョンの記録に入るか・残す期間」をまとめる。置き場所の名前はコードでは [generation/domain/layout.py](../../src/evertome/generation/domain/layout.py) の `BookPaths` が正本。

基盤を分けたあと（生成・観測・評価。[設計書の案](https://claude.ai/artifact/UN4bLCgQ6JP4R1kmuDxEbh)）も、本のファイルを書くのは**生成だけ**にする。観測と評価は、決まった口（約束）を通して読むだけにする。

## 全体の形

```text
books/
├── <本>/                  1 冊 1 フォルダ。book.json があれば本（登録の表はない）
│   ├── .git/              本ごとのバージョンの記録（ADR 0030）。区切りのたびに道具が記録する
│   ├── book.json          本の設定
│   ├── requirements/      要件書（会話・下書き・確定したバージョン・置かれた資料）
│   ├── design/            設計書（目次・部ごとの設計・検査の結果・確定したバージョン）
│   ├── manuscript/<章>/   原稿（draft.html）と出典（references.tsv）
│   ├── figures/ code/ assets/   図の元・サンプルコード・本が使う素材
│   ├── write/             執筆の進み具合・台帳・周ごとの記録
│   ├── finish/            仕上げの状態と報告
│   ├── revise/            修正項目と周ごとの記録
│   ├── chat/              チャット欄の会話
│   ├── research/          見に行ったリンク（visits.jsonl）
│   ├── verify/            コードの検証役の作業場所（原稿ではない）
│   ├── site/              書き出した本（作り直せる）
│   └── runs/              ループの実行の記録（トレース・チェックポイント・生ログ）
└── .trash/                消した本の移し先
```

## 本のファイル

「バージョンの記録」は本ごとの git に入るか（入らないものは [generation/domain/versioning.py](../../src/evertome/generation/domain/versioning.py) の `IGNORED_PATHS`）。「中身のバージョン」は、ファイルの中にバージョンの番号を持つか。

| ファイル | 形 | 書く側 | 主な読む側 | 中身のバージョン | バージョンの記録 |
|---|---|---|---|---|---|
| `book.json` | JSON（名前・作った日・コードを確かめるか など）。形と既定値は generation/domain/book.py の `BookMeta` だけに書き、読み書きは `BookMetaRepository`（generation/adapters/storage/book_meta.py。本のロックで囲む）を通す。ファイルにはあった項目と変えた項目だけを書き、知らない項目も残す | 本を作るとき・画面の設定 | ほぼ全部（`services.meta`・`settings_of`） | なし | 入る |
| `requirements/conversation.jsonl` | JSON Lines（要件定義の会話） | 要件定義（generation/adapters/storage/conversations.py） | 画面・要件定義 | なし | 入る |
| `requirements/draft.json` | JSON（要件書の下書き。主題・読者・範囲・目標 など） | 要件定義のエージェントの提案を道具が書く | 画面・確定 | なし | 入る |
| `requirements/versions/vNNN.json` | JSON（`version`・`committed_at`・`requirements`） | 要件書の確定 | 計画・執筆・仕上げ・修正の役 | **あり**（番号） | 入る |
| `requirements/resources/<名前>`・`extracted/` | 置かれた資料そのもの・文字に起こしたもの | 画面から置く・プログラムが起こす（ADR 0029） | 要件定義のエージェント | なし | 入る |
| `requirements/sessions/*.jsonl` | 生ログ（SDK のメッセージ） | 要件定義のセッション | リンクを集める処理 | なし | 入らない |
| `design/outline.json`・`parts/<部>.json` | JSON（目次・用語・約束ごと・部ごとの章の設計） | 計画の役（generation/adapters/storage/plan.py） | 執筆の役・画面 | なし | 入る |
| `design/reviews/round-NN.json`・`issues.md` | JSON・Markdown（設計書の検査の結果） | 計画の検査役 | 計画の役・画面 | 周の番号 | 入る |
| `design/vNNN.json` | JSON（確定した設計書） | 設計書の確定 | 執筆・進み具合 | **あり**（番号） | 入る |
| `manuscript/<章>/draft.html` | HTML（原稿の本文） | 執筆・仕上げ・直す役（エージェントがファイルの道具で書く） | 検査役・書き出し・画面 | なし | 入る |
| `manuscript/<章>/references.tsv` | TSV（キー・題・発行元と日付・URL・確認日・補足） | 執筆の役 | 引用の確かめ役・書き出し | なし | 入る |
| `figures/fig-NN-*.html`・`code/`・`assets/` | 図の元の HTML・サンプルコード・素材 | 執筆の役 | 図の検査役・コードの検証役・書き出し | なし | 入る |
| `write/progress.json` | JSON（`design_version`・章ごとの状態・表紙） | ループのコードだけ（エージェントには書かせない） | ループ・画面 | 設計書のバージョンを指す | 入る |
| `write/ledger.json` | JSON（`updated_at`・`entries`。決めごとの台帳） | 生成（台帳の取り込み。generation/application/ledger.py） | 執筆の役・チャット欄・画面 | なし | 入る |
| `write/conflicts.md` | Markdown（台帳のぶつかり） | 台帳の取り込み | 仕上げ・画面 | なし | 入る |
| `write/rounds/<章>/<試行>-<周>/` | JSON・差分（執筆と各検査役の結果・`changes.diff`） | 執筆のループ | 画面・振り返り | 試行と周の番号 | 入る |
| `finish/state.json`・`report.json` | JSON（仕上げの状態・報告） | 仕上げ（新しい仕上げで置き換える） | 画面・人の確認 | なし | 入る |
| `revise/items.json`・`rounds/<項目>/` | JSON（修正項目・周ごとの記録） | 修正のループ | 画面 | 周の番号 | 入る |
| `chat/conversation.jsonl` | JSON Lines（チャット欄の会話） | チャット欄 | 画面 | なし | 入る |
| `chat/sessions/*.jsonl` | 生ログ | チャット欄のセッション | リンクを集める処理 | なし | 入らない |
| `research/visits.jsonl` | JSON Lines（道具・URL・時刻・段階・役・場所・結果・返事の頭） | リンクを集める処理（ADR 0035） | 画面「参照したリンク」・API | なし | 入る |
| `research/scanned.json` | JSON（読み終えた生ログと位置） | リンクを集める処理 | 同じ処理（増えた分だけ読む） | なし | 入る |
| `verify/` | 検証役の環境・作り物・出力のログ | コードの検証役 | 合否（ログがあるか）・同じ役 | なし | 入る。ただし環境（`verify/env/`）と作業場所（`verify/work/`）は外す（#201） |
| `site/` | HTML・CSS・PNG（書き出した本） | 書き出し | 画面「成果物」・公開 | なし | 入らない |
| `.state.lock`・`.versioning.lock` | ロック | 書き換えのとき | 同じ処理 | ― | 入らない |

## 実行の記録（runs/）

ループを 1 回動かすたびに `runs/<日時>-<グラフ>-<4 桁>/` を作る。実行器（エンジン）は書くだけ、画面は読むだけ。つながりはこのファイルだけ（[workflow/runtime/run_store.py](../../src/evertome/workflow/runtime/run_store.py)）。

| ファイル | 形 | 書く側 | 読む側 |
|---|---|---|---|
| `run.json` | JSON（実行の ID・グラフとバージョン・状態・始めと終わり・待ちの理由・再開の時刻） | 実行器 | 画面・再開 |
| `graph.json` | JSON（グラフの形） | 実行器 | 画面の図 |
| `checkpoint.json` | JSON（グラフの入れ子と、仕事の単位の段のトレース ID・手数・辺を通った回数・実行中のノード） | 実行器（ノードの切れ目ごと） | 再開・画面「いまここ」 |
| `domain.json` | JSON（本の側の対応表） | 実行器 | 画面 |
| `spans.jsonl` | JSON Lines（終わったスパン：trace_id（仕事の単位ごと）・span_id・親・名前・時刻・状態・属性・出来事・ほかのトレースへのリンク） | Tracer（追記） | 画面のトレース・集計（観測の基盤 `observability/`。#503）・リンクを集める処理 |
| `live.json` | JSON（開いているスパン） | Tracer（書き換え） | 画面 |
| `sessions/<役>-<16 桁>.jsonl` | 生ログ（エージェント 1 回分の SDK のメッセージ） | エージェントの実行 | リンクを集める処理 |

`runs/` の直下には、実行をまたぐものとして `control.json`（画面の操作：望む状態・次に始めるグラフ・プロセス番号）、`STOP`（止める合図）、`LOCK`、`loop.log`、`notifications.jsonl` がある。

## バージョンについて（今の事実）

- **中身のバージョン**は、要件書と設計書の確定（`vNNN.json`）、進み具合が指す設計書のバージョン、試行と周の番号にある。
- **ファイルの形のバージョン（スキーマのバージョン）は、どのファイルにもない。** 読む側は、欠けた項目を既定値で補って読んでいる（例：`Checkpoint.from_json` の `data.get("step", 0)`）。形を変えるときは、古い形も読めるように書く決まりで保っている。読んだものを API の形に移す側（見回りの `BookStatus` など）も、欠けた項目を既定値（空の辞書など）にしてから渡す（#481：`wait_values` のない古い `run.json` で状態の API が落ちた）。`run.json` は `read_run_record`（`workflow/runtime/run_store.py`）だけで読み、あとから足した項目が欠けていても `null` でも既定値（`wait_values` は `{}`、`resumed_at` は `[]`）にそろえてから渡す（#498：`null` の記録で実行の API が落ちた）。
- 本ごとの git が、ある時点の本のファイル一式のバージョンになる（ADR 0030）。区切りは、ループの前後・要件書と設計書の確定・章の試行の結果・修正項目の結果・公開。
- 実行の記録（`runs/`）は git に入らないので、git のバージョンと実行のつながりは、実行の時刻でしか取れない。

この事実は、基盤どうしの約束 1「バージョンの印」（本・章・試行・周・設定のバージョン・本の git のバージョン）の前提になる。新しく足す記録（観測の記録・評価の記録）は、はじめから形のバージョンとバージョンの印を持たせる。今あるファイルに形のバージョンを足すかは、観測の設計（#190）で決める。

## 知識の置き場所（ADR 0036）

決めごとの台帳（`write/ledger.json`）・出典（`manuscript/<章>/references.tsv`）・見に行ったリンク（`research/visits.jsonl`）を、ここでは「知識」と呼ぶ。

- 置き場所は生成の中（本のフォルダ）のまま。4 つめの基盤にはしない。
- 書くのは生成だけ。観測と評価は、約束 4「成果物を読む API」を通して、バージョンの印つきで読むだけにする（ファイルを直接読まない）。
- 本をまたいで使い回す仕組みは作らない。同じ資料を本ごとに取り直すのは、品質のためにそのままにする（ADR 0035）。使い回しが要るときになったら、この口の向こうを別のサービスに切り出す。

## 残す期間

今は、道具は何も自動で消さない。消すのは、人が本を消したとき（`books/.trash/` に移す）、仕上げをやり直したとき（前の `finish/` を置き換える）、修正で増えたファイルだけ。

2026-12-10 に 8 冊を数えると、本のフォルダは合わせて約 6.6GB で、そのうち `runs/` が約 4.3GB（本ごとに 8〜9 割）だった。`runs/` は git に入らないので控えもない。生ログから要るところ（見に行ったリンク）は `research/` に移してあるが、トレース（`spans.jsonl`）は `runs/` にしかない。

| もの | 今 | 決まり |
|---|---|---|
| 本のファイル（バージョンの記録に入るもの） | 消さない。git と控えに残る | 今のまま |
| `runs/` のトレースと状態 | 消さない。控えなし | 観測の基盤（#190）でトレースの置き場を移すときに、残す期間と控えを決める |
| `runs/` と `*/sessions/` の生ログ | 消さない。控えなし | 同上。要るところを先に取り出してから消せる形にする |
| `site/` | 書き出しのたびに作り直す | 今のまま |
| `verify/` | 消さない | 出力のログ（`verify/<章>/`）は合否の証拠なのでバージョンの記録に残す。環境と作業場所は作り直せるので記録に入れない（#201） |

## わかっている問題

- LLM_入門 の過去のバージョンの記録には、#201 で外す前の `verify/work/`（学習のチェックポイントなど）が残っている。記録は書き換えないので消さない（2026-12-10 に `git gc` をかけ、.git は 49MB）。
- 実行の記録と本の git のバージョンを、時刻でしかつなげない（上の「バージョンについて」）。約束 1 で直す。

## 出典

- [generation/domain/layout.py](../../src/evertome/generation/domain/layout.py)、[generation/domain/versioning.py](../../src/evertome/generation/domain/versioning.py)、[workflow/runtime/run_store.py](../../src/evertome/workflow/runtime/run_store.py)、[workflow/tracing/tracer.py](../../src/evertome/workflow/tracing/tracer.py)
- 2026-12-10 に本人の Mac の books/ 8 冊で確かめた大きさとファイル
- [#188](https://github.com/hrt-0522/evertome/issues/188)
