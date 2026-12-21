# 配布（delivery）

本のサイトを公開の先へ出す流れを、生成から切り離した 4 つめの基盤にする設計。決めたことは [ADR 0047](../adr/0047-split-delivery-platform.md)。Reading Room を別のリポジトリにすることは [ADR 0066](../adr/0066-split-reading-room-repository.md)。ほかの基盤との分け方は [architecture/solution-strategy.md](../architecture/solution-strategy.md)、記録の形は [observability.md](observability.md)、評価は [evaluation.md](evaluation.md)。

この文書は今の形を書く。公開の先は Reading Room（GitHub の `hrt-0522/reading-room`）で、Cloudflare Pages がそれを直接組み立てる（[ADR 0106](../adr/0106-publish-through-github-api-to-pages.md)）。まだ作っていないところは、下の「移り方」と「未決事項と推奨」に書く。本のサイトの作り方（ページ・CSS・図）は [book-site.md](book-site.md)。

## ねらい

- 生成は「公開してよい本のバージョン」を作って渡すだけにする。どこへ・いつ出すか、上げるか、戻すかは配布が決める。
- テスト公開で確かめたものと、公開に出るものを同じにする（一度作ったものを、作り直さずに上げる）。
- どの本のどのバージョンが、どこに、いつから出ているかを、いつでも答えられるようにする。前のものに戻せるようにする。
- 公開の流れの時間・失敗・戻した回数を、観測の基盤で見られるようにする。

## 今あるもの

| 場所 | していること |
|---|---|
| `entrypoints/publishing.py` | テスト公開・公開・戻すの流れを組む。生成と配布の両方を知ってよいのはここだけ |
| `generation/application/publishing.py` | 生成の受け持ち：本のバージョンの記録から本を一時の場所に取り出し、今の道具でページ・CSS・図をまるごと作り直して、リリース（約束 5）にする。ループは止めず、最後に記録したバージョンを使う |
| `delivery/application/deployments.py` | リリースを置き場に置く・テスト公開に出す・作り直さずに公開に上げる・戻す。出した 1 回を配布の記録に残す |
| `delivery/application/publishing.py`・`delivery/domain/publishing.py` | 公開の設定、公開の先（テスト公開・公開）、URL |
| `delivery/adapters/release_store.py` | 成果物の置き場（`books/.publish/releases/<release_id>.tar`）と配布の記録（`books/.publish/deployments.jsonl`、書き換えない） |
| `delivery/adapters/reading_room.py` | Reading Room に出す（GitHub の API だけ）：Release に tar を添付し、望む状態（`environments/staging.json`・`production.json`）のその本の行を書き換えてコミットし、テスト公開なら `preview` を進める。組み立てて配るのは Cloudflare Pages |
| `entrypoints/api/routers/publish.py` | 公開の設定と、公開・戻す・配布の記録・公開の条件の API |

前の形（2026-12-11 まで）で困っていたこと（毎回作り直すのでテスト公開と公開の中身が違いうる、ループが止まっているときしか出せない、出ているものの記録がない、時間と失敗が見えない）は、#318〜#320 と Reading Room への切り替え（#416・#417）で直した。残っているのは、置き場が本の置き場 `books/` の中にあること（下の未決事項）。

## 全体の形

```mermaid
flowchart LR
    subgraph generation["生成の基盤"]
        book[("本のフォルダ<br>（本ごとの git）")]
        build["公開できる本のバージョンを作る<br>（そのバージョンの写しから組み直す）"]
        book --> build
    end
    subgraph delivery["配布の基盤（delivery）"]
        store[("成果物の置き場<br>（書き換えない）")]
        preview["テスト公開<br>（preview）"]
        approve{"人が確かめて<br>「公開」"}
        production["公開<br>（production）"]
        ledger[("配布の記録<br>（どこに何が出ているか・履歴）")]
        store --> preview --> approve -->|上げる| production
        production -.->|戻す：前のリリースを出し直す| store
        preview --> ledger
        production --> ledger
    end
    subgraph outside["外（ADR 0106）"]
        site["Reading Room<br>hrt-0522/reading-room<br>Release・望む状態・preview と main"]
        pages["Cloudflare Pages<br>（push で組み立てる）"]
        site --> pages
    end
    build -->|"約束 5：公開できる本のバージョン"| store
    preview --> site
    production --> site
    delivery -->|"OTLP：流れの記録"| collector["観測の基盤"]
    evaluations["評価の基盤"] -->|"公開中のバージョンを読む"| ledger
    approve -.->|"公開の条件：関門の判定・採点を見る"| collector
```

## 持つもの・持たないもの

| | 持つもの | 持たないもの |
|---|---|---|
| 生成 | 本のフォルダ、本のバージョンの記録と控え、ページの組み方（テンプレート・CSS・図）、**公開できる本のバージョンを作ること** | どこへ出すか、いつ出すか、上げる・戻す、公開用リポジトリ、トップのページ |
| 配布 | 成果物の置き場、公開の先（環境）、出す・上げる・戻す、承認、配布の記録、トップのページ（本をまたいだ目次）、公開の設定、公開用リポジトリと Cloudflare Pages とのつながり | ページの組み方、本のフォルダ、本の git、関門の判定や採点の中身（読むだけ） |

配布のうち、トップのページ・望む状態・組み立て・Cloudflare Pages へ出すことは、別のリポジトリ Reading Room に移す（[ADR 0066](../adr/0066-split-reading-room-repository.md)。下の「Reading Room を別のリポジトリにする」）。

境目の決まり：

- 配布は生成のコードを import しない。生成も配布のコードを import しない。話すのは約束の型（`contracts/`）を通してだけ。import-linter で禁じる。
- 配布は `books/` を読まない。受け取ったパッケージと、自分の置き場だけを見る。
- 配布はページを組み直さない。組み方を知っているのは生成だけ。トップのページだけは、本をまたぐので配布が組む。

### 本の控えは配布に入れない（推奨）

本の控え（本ごとの git を非公開の GitHub に送ること。[ADR 0030](../adr/0030-per-book-git-history.md)）は、本のデータをなくさないための写しで、生成の置き場の持ち物。読者に届けるための公開とは、目的も、動く時（区切りごと）も違う。今は公開の最後に控えへ送っている（`push_quietly`）が、これは生成の「バージョンを記録したら控えに送る」に寄せる。

## 約束 5：公開できる本のバージョン

生成から配布へ渡すもの。基盤どうしの約束 1〜4（[observability.md](observability.md)・[evaluation.md](evaluation.md)）に足す。ほかの約束と同じく、型（Pydantic）で書き、バージョンを付け、契約テストで守る。

中身は 2 つ。**サイトのファイル一式**と、**説明書き**（`manifest.json`）。まとめて 1 つのパッケージ（tar）にし、中身の指紋で名前を付ける。

| 説明書きの項目 | 中身 | 今 |
|---|---|---|
| `schema_version` | この約束のバージョン | ない |
| `release_id` | パッケージの中身の指紋（SHA-256） | ない |
| `book.id`・`book.slug`・`book.title` | 本の ID・公開用の名前・題 | 公開のたびに渡している |
| `book.git_version` | もとにした本のバージョン（約束 1 の `textbook.book.git_version`） | 本の git に「公開」の区切りとして残すだけ |
| `service.version` | 組み立てた道具のバージョン（約束 1） | ない |
| `built_at` | 作った時刻 | ない |
| `metadata` | 紹介に使う項目（説明・読者・目標。今の `PublishMetadata`） | 公開のたびに渡している |
| `files` | ファイルごとの道（path）と指紋 | ない |

決まり：

- **一度作ったパッケージは書き換えない。** 同じ `release_id` は、いつ読んでも同じ中身。
- **本のバージョンの写しから作る。** 本のフォルダの今の `site/` ではなく、記録した本のバージョンを一時の場所に取り出し、そこで今の道具で組み直す。だからループを止めずに作れる（今の困りごと 2 が消える）。
- **公開の前に必ず組み直す今の決まり（#82）は残す。** 道具を直したら、次に作るパッケージに入る。違うのは、作るのはリリースを作るときの一度だけで、上げるときには作り直さないこと。
- **本のサイトの決まり**（ADR 0066）：中身は Reading Room の `<公開用の名前>/` の下に置かれるので、その下だけで完結させる（ほかの本やサイトの根を指す道を使わない）。外のサイトを読み込まない（サイト全体の CSP は `'self'` だけ）。サイトの根のファイル（`/favicon.ico`・`/robots.txt`・`/_headers` など）は Reading Room が出し、本は持たない。
- **説明書きの形は JSON Schema でも渡す**（#415）：型（`contracts/delivery.py` の `release_manifest_json_schema`）から、リポジトリの [contracts/release-manifest.v1.schema.json](../../contracts/release-manifest.v1.schema.json) に書き出す（`uv run evertome contract-schemas`）。書き出しが型と合っているか、型が作る説明書きが通るか、型が受け付けないものを JSON Schema も受け付けないかは、`tests/contracts/test_release_manifest_schema.py` が確かめる。ファイルの名前に約束のバージョンを入れ、バージョンを上げたら新しいファイルにする。

## 流れ

| 段 | する基盤 | すること |
|---|---|---|
| 1. 作る | 生成 | 本のバージョンを記録し、その写しからページと CSS を組み直し、パッケージを作る |
| 2. 置く | 配布 | パッケージを確かめ（指紋・説明書きの形）、成果物の置き場に置く |
| 3. 出す | 配布 | 公開の先の「望む状態」（本ごとにどのリリースか）を reading-room に書き換える。Cloudflare Pages がそのブランチ（本番は main、テスト公開は preview）を組み立てる（ADR 0106） |
| 4. 上げる | 配布（人が決める） | テスト公開に出ているリリースを、作り直さずに公開に出す |
| 5. 戻す | 配布（人が決める） | 前に出したリリースを選び、3 と同じ手順で出し直す |
| 6. 記録する | 配布 | いつ・どの公開の先に・どのリリースを・誰の操作で・結果・reading-room のコミットを、配布の記録に残す |

画面のボタンは、今の 2 つを次の意味にする（2026-12-11 本人が選んだ）：

- **テスト公開**：1〜3。最新の本のバージョンからリリースを作り、テスト公開に出す。
- **公開**：4。テスト公開に出ているリリースを、そのまま公開に上げる。テスト公開をしていない本は、先にテスト公開を求める。
- **戻す**（新しく足す）：5。公開の先ごとに、前のリリースの一覧から選ぶ。

実験の本（モデルを比べるための本。book.json の `experiment`）は、テスト公開・公開・戻すのどれも受け付けない（#522、[ADR 0096](../adr/0096-per-book-model-lineups-for-experiments.md)）。生成の側の「写す前に分かる問題」（`check_ready_to_publish`）で断るので、リリースも作らない。

公開の先（環境）は、今の 2 つ（テスト公開・公開）のまま。トップのページ（Reading Room の目次）は、公開の先の「望む状態」から配布が組み直す。

## 観測へのつなぎ

記録は OTLP で観測の基盤に送る（[ADR 0037](../adr/0037-otlp-and-contracts-first.md)）。名前は OpenTelemetry の CI/CD とデプロイの規約に合わせる。

| 記録 | 名前 |
|---|---|
| 流れの 1 回（テスト公開・公開・戻す） | CI/CD の規約の「パイプラインの 1 回」のスパン。名前は `{action} {pipeline}`（例：`RUN publish-book`）、結果は `cicd.pipeline.result` |
| 段（作る・置く・出す・反映・push） | 「パイプラインのタスク」のスパン。`cicd.pipeline.task.name`・`cicd.pipeline.task.run.result` |
| 公開の先・配布 | `deployment.environment.name`（テスト公開は規約の値の `staging`、公開は `production`）・`deployment.id`（配布の記録の ID）・`deployment.status` |
| 本とバージョン | 約束 1 の `textbook.book.id`・`textbook.book.git_version`・`service.version` に、`textbook.release.id` を足す |

#312 で測る段ごとの秒数は、この段のスパンに移す。CI/CD の規約は「リリース候補」、`deployment.id`・`deployment.status` は「開発中」で、名前が変わりうる。観測と同じく、名前の一覧にバージョンを付けて受け止める。

メトリクスは、ソフトウェアの配布でよく使う 4 つの指標（DORA）を本に読み替えて持つ。

| 指標 | 本での意味 |
|---|---|
| 出した回数 | 公開の先ごと・本ごとの、期間あたりの回数 |
| 出るまでの時間 | 本のバージョンを記録してから、公開に出るまで |
| 戻した割合 | 公開に出したリリースのうち、戻したものの割合 |
| 戻すまでの時間 | 公開に出してから、戻し終えるまで |

## 評価へのつなぎ

- **公開の条件**：公開に上げる前に、そのリリースの本のバージョンについて、関門の判定（脇に置いた章がないか、仕上げが済んだか）と、外からの採点があればその点を、観測と評価の基盤から読んで画面に並べる。配布は判定や点を自分で計算しない。最初は見せるだけで、止めない（推奨。上げるかは人が決めるため）。
- **評価が読むもの**：評価の基盤の「本番の本の後からの採点」は、公開に出ているリリースの `book.git_version` を配布の記録から読み、その本のバージョンを約束 4 で読んで採点する。読者が読んでいるものを採点できる。

## 道具のリリースとの関係（推奨）

道具そのもののリリース（#237 のタグと Release、#287 の自動の取り込み）も、配布の基盤に入れる。ただし流れは本の配布と別にする。

- 共通にするもの：言葉と記録（リリース・公開の先・出す・戻す・配布の記録・4 つの指標・観測の名前）。
- 分けるもの：作る所（道具は GitHub Actions がタグと Release を作る）と、出す所（道具は Mac の取り込み役が取り込んで起こし直す）。
- 取り込み役は、画面のサーバーの外の小さなプロセスにする。起こし直す仕組みを、起こし直されるものの中に置かない（新しいコードで起きなかったときに、前のタグに戻せなくなるため）。

理由：エンタープライズの配布の基盤は、アプリも中身も同じ言葉（成果物・環境・上げる・戻す）で扱い、記録と指標を 1 か所で見る。本と道具を別の仕組みにすると、「戻した割合」などを 2 か所で別に数えることになる。

## モジュールの形（推奨）

```text
src/evertome/
├── contracts/           基盤どうしの約束の型（Pydantic）。どの基盤からも import してよく、ほかの基盤を import しない
│   └── delivery.py      約束 5
└── delivery/            配布の基盤。中は domain・application・adapters に分ける
    ├── domain/          リリース・公開の先・望む状態・配布の記録、公開用の名前の規則
    ├── application/     置く・出す・上げる・戻す、トップのページ
    └── adapters/        成果物の置き場、公開用リポジトリ（git）、Cloudflare Pages
```

import-linter に足す約束：

- `evertome.delivery` は、`application`・`domain`・`workflow`・`adapters`（生成の部品）を import しない。
- 生成の部品は `evertome.delivery` を import しない。
- 組み立て（`entrypoints/bootstrap.py`）と API の入口だけが、両方を知ってよい。

評価と観測の基盤のモジュールも、同じ形（`contracts/` と基盤ごとのパッケージ）にそろえる（推奨）。

## 移り方

どの段も、戻すときはその段の PR だけを戻せば済む大きさにする。

1. #312（公開の各段の秒数をログに残す）を先に入れる。公開のコードを動かす前に、今の時間を測っておく。
2. 約束 5 の型を `contracts/delivery.py` に書き、契約テストを足す。
3. `delivery/` を作り、今の公開のコード（`generation/domain/publishing.py`・`adapters/publish/`・`generation/application/publishing.py` の公開の部分・公開の設定の API）を移す。振る舞いは変えない。import-linter の約束を足す。（#317 で済み。生成と配布をつなぐ流れは `entrypoints/publishing.py`、ロックと印は基盤をまたぐので `common/file_lock.py`・`common/etags.py` に移した）
4. 生成に「公開できる本のバージョンを作る」を足す（本のバージョンの写しから組み直してパッケージにする）。ループを止めずに作れるようにする。（#318 で済み。ループが動いていれば最後に記録したバージョンから作る。図の PNG も作り直す。取り込んだ本（site_frozen）は、ループが書き換えない今の site/ を使う）
5. 成果物の置き場と配布の記録を作り、「公開＝上げる」「戻す」を API と画面に足す。（#319 で済み。置き場は `books/.publish/releases/<release_id>.tar`、記録は `books/.publish/deployments.jsonl`（1 回 1 行、書き換えない）。今の中身は公開の先と本ごとに最後に成功した 1 回から決める。リリースは、今出ているものと本ごとに新しい 5 つを残す。API は `POST /books/{id}:publish`（production は上げる）・`POST /books/{id}:rollback`・`GET /books/{id}/deployments`。残り：置き場を `books/` の外に移す、トップのページを望む状態から組み直す、本の一覧に公開の状態を出す（#101）、記録に「誰の操作で」を足す（観測の #320 と一緒に））
6. 観測：パイプラインと段のスパン、4 つの指標を出す（観測の移り方 2 以降に合わせる）。（#320 で済み。名前は `delivery/application/telemetry.py` に一覧のバージョン付きで書いた。流れの 1 回は `RUN publish-book`（`textbook.deployment.action` で出す・上げる・戻すを分ける）、段は `common/timing.py` の StepTimer がタスクのスパンにする。指標は `textbook.delivery.deployments`（出した回数。戻した割合はこれを action で分けて数える）・`textbook.delivery.lead_time`（公開に出たとき、本のバージョンの記録から）・`textbook.delivery.time_to_restore`（戻したとき、戻される前のものを出してから）。送り先がなければ何も送らない。ログの 1 行（#312）は残す）
7. 公開の条件（関門の判定と採点を見せる）と、評価が公開中のバージョンを読む口を足す（#321 で済み。`GET /books/{id}/publish-conditions` が、テスト公開に出ている本のバージョンについて、進み具合（関門を通った章・脇に置いた章・まだの章・仕上げ。約束 4 の `progress` で、その本のバージョンの記録から読む）と、評価の基盤の機械の採点のまとめを返し、画面の「公開」のボタンの下に並べる。見せるだけで止めない。組み立ては `entrypoints/evaluating.py` で、配布は判定も点も計算しない。関門の判定は、観測の置き場（ファイル→DuckDB）ができるまで、観測ではなく本のバージョンの記録から読む。評価が公開中のバージョンを読む口は、プロセスの中では `delivery/application/deployments.py` の `current_release`、API では `GET /books/{id}/deployments` の `environments[].current.book_version`）。
8. 道具のリリース（#237・#287）を同じ言葉と記録にそろえる。
9. プロセスを分ける（最後。仕事をワーカーに移す #270 と一緒に考える）。

## Reading Room を別のリポジトリにする（ADR 0066）

配布用のサイト Reading Room を、TC から別のリポジトリ `hrt-0522/reading-room`（Mac では `~/Private/Tech/Dev/reading-room`）に分ける。決めたことと理由は [ADR 0066](../adr/0066-split-reading-room-repository.md)。ここでは形と移り方を書く。

```mermaid
flowchart LR
    subgraph tc["Evertome（作る側）"]
        build["リリースを作る<br>（本のバージョンの写しから）"]
        ask["画面のボタン<br>テスト公開・公開・戻す"]
    end
    registry[("リリースの置き場<br>reading-room の GitHub Release<br>（書き換えない・名前は指紋）")]
    subgraph rr["Reading Room（並べて配る側）"]
        desired[("望む状態<br>environments/staging.json<br>environments/production.json")]
        shell["殻<br>トップ・見た目・ファビコン<br>_headers・robots.txt"]
        assemble["組み立て<br>リリースを引いて指紋を確かめ<br>dist/ に写す"]
        desired --> assemble
        shell --> assemble
    end
    pages["Cloudflare Pages<br>（reading-room を見て組み立てる）"]
    build -->|"押す：GitHub の API で置く"| registry
    ask -->|"押す：GitHub の API で望む状態を変えるコミット"| desired
    registry -->|"引く"| assemble
    assemble --> pages
    desired -.->|"git の履歴＝配布の記録"| ask
```

### 望む状態の形

公開の先ごとに 1 ファイル。本の公開用の名前ごとに、出すリリースを 1 つ書く。

```json
{
  "schema_version": "1",
  "books": {
    "llm-intro": {
      "release_id": "<SHA-256>",
      "store": "github-release:hrt-0522/reading-room@release-<指紋の頭 12 文字>"
    }
  }
}
```

- 本の題・紹介・本のバージョンは、ここに写さない。リリースの説明書き（約束 5）から読む
- 「公開した日時」は、その本の行を最後に変えたコミットの時刻
- 上げる＝`staging.json` の行を `production.json` に写すコミット。戻す＝前のコミットの行に戻すコミット。どちらも 1 コミット 1 冊にする
- 殻（トップ・見た目）の変更は、ふつうのコードの変更として PR で入れる。本の行の変更と混ぜない

### 組み立ての決まり

- 望む状態に書いたリリースを全部引き、説明書きを JSON Schema（約束 5 の写し）で確かめ、ファイルごとの指紋を確かめる。1 つでも合わなければ、何も出さずに失敗する
- 受け取ったファイルは書き換えない。`dist/<公開用の名前>/` にそのまま写す
- トップの一覧（今の `catalog.json`）は、望む状態と説明書きから組み立てのたびに作る。git には入れない
- 組み立ての結果（`dist/`）は git に入れない

### 約束 5 の共有

- TC：`contracts/release-manifest.v1.schema.json` を型から書き出して置く。型と食い違えば TC のテストが落ちる
- Reading Room：同じファイルの写しを持つ。TC の main と違えば Reading Room の CI が落ちる（作り手と受け手の両方で守る）
- 約束 5 に「本のサイトの決まり」を足す：中身は `<公開用の名前>/` の下で完結する。外のサイトを読み込まない。サイトの根のファイル（`/favicon.ico` など）は Reading Room が出す

### 移り方

どの段も、戻すときはその段の PR だけを戻せば済む大きさにする。

1. 【本人】`hrt-0522/reading-room` を作る（クラウドの gh では作れないため、Mac の gh で）
2. TC：約束 5 の JSON Schema を書き出し、契約テストを足す
3. Reading Room：土台（uv・ruff・pytest・CI）、殻（今の `top_page.py` の中身・ファビコン）、組み立て。手元の置き場のフォルダから組み立てて、今の `textbook_site` と同じ中身ができることを確かめる
4. TC：テスト公開・公開・戻すを「置き場に置く＋Reading Room の望む状態を変えるコミット」に替える。`top_page.py`・`git_publisher.py`・`books/.publish/repo` を消す（#416 で済み。そのときは Mac の手元の写しと `reading-room deploy` で textbook_site に出していた）
5. 置き場を reading-room の GitHub Release に替える（[ADR 0106](../adr/0106-publish-through-github-api-to-pages.md)。0066 の「本ごとの控えの Release」から改めた）
6. Cloudflare Pages が reading-room を直接組み立てる（reading-room #18・#20）。Evertome は GitHub の API だけで、Release に置き、望む状態を書き換え、テスト公開なら `preview` を進める（#417）。4 冊を出し直したら `textbook_site` と前の Pages のプロジェクトを片付ける
7. 公開の先への変更に PR とレビューを必須にする（承認を GitHub の仕組みに移す）

## 未決事項と推奨

| 未決 | 推奨 | 決める時期 |
|---|---|---|
| 道具のリリースを配布に入れるか | 入れる。言葉と記録は共通、流れは別（上） | 移り方の 8 の前 |
| 成果物の置き場 | アプリのデータの置き場（`books/` の外）のファイル。EC2 に移す段で S3 のようなオブジェクトの置き場に替える。#319 では、公開の設定と同じ `books/.publish/` に置いた（移すのは公開の設定と一緒に） | 公開の設定を移すとき |
| `books/.publish/` の移し先 | 配布の置き場に移す（設定・公開用リポジトリの写し） | 移り方の 3 |
| 公開の条件で止めるか | 最初は見せるだけ。止める条件は、評価の採点役を確かめてから | 移り方の 7 |
| 古いリリースを消す決まり | 公開の先に出ているものと、その前の 5 つは残す。ほかは消してよい | 移り方の 5 |
| 公開の先への出し方 | 決めた：Cloudflare Pages が reading-room の `main`（本番）と `preview`（テスト公開）を見て組み立てる。Evertome は GitHub の API だけで出す（[ADR 0106](../adr/0106-publish-through-github-api-to-pages.md)・reading-room の ADR 0003） | 済み（2026-12-15） |
| 本のページにファビコンの link を書くか | 書かない。ブラウザはサイトの根の `/favicon.ico` を探す。SVG を使いたくなったら約束 5 の「本のサイトの決まり」に `/favicon.svg` を足す | 移り方（Reading Room）の 3 |

## 出典

- [#314](https://github.com/hrt-0522/evertome/issues/314)、[#410](https://github.com/hrt-0522/evertome/issues/410)
- 2026-12-11 本人：「デプロイのパイプラインもちゃんと分離した方がいい。生成の中にある必要はない。責任分離した方がいい」「本来あるべき設計の姿は切り離した存在」
- [OpenTelemetry の CI/CD のスパンの規約](https://opentelemetry.io/docs/specs/semconv/cicd/cicd-spans/)、[deployment の属性](https://opentelemetry.io/docs/specs/semconv/registry/attributes/deployment/)（2026-12-11 に確かめた）
- [OpenTelemetry が CI/CD の観測に広がる（2025）](https://opentelemetry.io/ja/blog/2025/otel-cicd-sig/)

### 教材を含む本

章から参照する images/ の SVG、assets/ の固定スクリプトと CSS、media/ の WebM と WebVTT も
通常のリリースに含める。生成時の動画の条件は [構成](../architecture/folders.md) を参照。
読者側は同一オリジンから配信する。外部の実行サービスや AI の接続先は不要。

#### 同じ説明のコードと勾配降下を連携する

[計画の判断](../adr/0110-material-selection.md)に沿って説明ごとに選ぶ。設計書の
`sections[].points[]` で `link: "rate-percent"` を明示すると、同じ項目の
`editor`（python-int-v1）と `animation`（gradient-v1）を並べ、学習目標と試し方を添える。
指定のない項目は複数選択でも独立させる。文字列の旧項目には教材を加えない。

- 初期コードの出力は 1〜150 の整数 1 個。100 で割った値が `animation.rate` と一致し、最後の x が `animation.expected` と合うことを検査する。動画を選ぶ場合は `video.gradient` を初期設定と一致させる。SVG と動画は任意で、同じ説明の下に選んだ順で置く。
- 実行すると学習率、曲線上の点、各歩の位置・損失を更新する。初期例の損失の列、手順図、字幕と動画は固定する。エラーや停止では直前の計算を保つ。JavaScript が無効でも初期コード、結果、目標、代替説明と書き起こしを読める。
- [章の展開](../adr/0111-static-templates.md)と再構築は同じ処理を通る。配布形式は従来と同じ。新しい教材の種類や通信先を追加しない。

[見本の画面・再現方法](../development/linked-learning-workspace.md)
