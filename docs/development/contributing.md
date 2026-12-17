# 開発の約束

直すときの手順と、ブランチ・コミット・PR の書き方、出す前に確かめることです。コードの置き場所は [architecture/](../architecture/layers.md)、文書の置き方は [docs/README.md](../README.md) にあります。バージョンの付け方と変更の記録は [releases.md](releases.md) にあります。

2026-11-12 から、コミットのメッセージを [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) にそろえます。それより前のコミットは書き換えません。

## 0. 直すときの手順

機能を足すのも、不具合を直すのも、文書を直すのも、同じ手順で進める。

1. **Issue に書く**：何を直すか（不具合なら、起きること・再現の仕方・影響）を GitHub の Issue に書く。細かい手順と経過も Issue に残す
2. **ブランチを切る**：main から、Issue ごとに 1 つ切る（名前は 2 節）
3. **テストを先に書く**（コードを変えるとき）：直す前にテストを書いて回し、**落ちることを確かめる**。落ちないなら、テストが不具合を捕まえていないか、思っていた原因が違う。落ちるのを見てから、コードを直して通す
   - 振る舞いを変えないリファクタリングは、新しいテストの代わりに、今のテストが通り続けることで確かめる（足りなければ、先に今の振る舞いを押さえるテストを足す）
   - 文書だけの変更には、テストは要らない
4. **出す前に確かめる**（4 節）
5. **コミットしてプッシュし、PR を下書き（draft）で作る**：1 つの PR は 1 つの変更。main には squash で 1 つのコミットとして入り、その題は PR の題になる。だから PR の中で直しを追いコミットにしてよい（force push で 1 つにまとめなくてよい）。PR の本文に `Closes #番号` を書き（マージすると Issue が閉じる）、`automerge` のラベルを付けてから「準備完了（Ready for review）」にする。API なら `POST /repos/{owner}/{repo}/pulls` に `draft=true` を付けて作り、ラベルを付けたあと準備完了にする（画面のボタンか `gh pr ready`）。下書きの PR では重い検査が動かないので、ラベルを付ける前に重い検査が走って二重に動くことがない（#408）
6. **列の順にマージされる**：`automerge` のラベルがあれば、自動マージ（`.github/workflows/automerge.yml`、決め方は `scripts/automerge_queue.py`。#76・#236）が、ラベルの付いた PR を**番号の小さい順に 1 本ずつ**進める。先頭の PR だけに main を取り込み、CI を動かし、通れば squash でマージして次の先頭へ進む（マージキューの代わり。マージキューは個人の非公開リポジトリでは使えない）。main の取り込みと重い CI は一度に 1 本だけ動く。フォークから来た PR はラベルがあっても並べない（列は書き込みの権限で動くので、外の人のコードは人が見てからマージする。#426）
   - main はルールセットで守られている（[operations/github.md](../operations/github.md)）。main に直に push できず、CI の「CI（重い検査まで通った）」の印のない PR はマージできない。印は重いジョブまで全部通ったときだけ出る
   - ラベルの付いた PR は、push しても重い検査（Python・API・画面）を動かさない。動くのは軽い検査（PR の決まり・文書の鮮度）だけ。重い検査は列の先頭になってから 1 回だけ動く。だから出す前の確かめ（4 節）は手元で必ず済ませる。並べて出した PR がそれぞれ検査を動かすと、1 本マージするたびに全部やり直しになり、n 本で n×(n+1)/2 回 CI が動く（2026-12-09 に Actions の無料の分を使い切った）
   - 下書きにせずに作ってからラベルを付けると、作ってから付けるまでの数秒で重い検査が始まり、付けたときに取り消される（取り消すまでの分も数えられる）。必ず下書きで作る
   - CI が落ちた PR は飛ばして次へ進む。直して push し直すと、列の順番（番号の順）に戻る
   - CI を通し終えて main より遅れていない PR は、番号に関係なく先にマージする。重い CI がどれかで動いているあいだは、ほかの PR の CI を動かさない（番号の小さい PR が列に戻ってきても、重い CI は 1 本だけ。#250）
   - 取り込みがぶつかったとき、または main の新しい変更に .github/workflows/ の変更が入っているとき（自動マージの権限ではワークフローを書き換えられない。#166）は、`automerge` を外して PR にそう書く。手で main を取り込んで push し、ラベルを付け直す
   - 列が止まって見えるときは、Actions の「自動マージ」を手で動かす（workflow_dispatch）と、今の状態から進め直す
   - 自動でマージしたくない PR にはラベルを付けない。ラベルのない PR は、準備完了にしたあと push するたびに重い検査まで全部動く（下書きのあいだは動かない）
   - 文書だけの PR（docs/ の下か .md だけ）は、重い検査の中身を tests/docs だけに縮める（scripts/ci_scope.py。#235。[testing.md](testing.md) の 4 節）

Issue とのつながりは CI の「PR の決まり」が確かめる（`scripts/check_pr_rules.py`。#116）。ブランチ名が 2 節の形でない、PR の題が 1 節の形でない、本文に `Closes #番号` がない、ブランチ名の番号を本文で閉じていない、その Issue がない・閉じている、のどれかなら CI が落ち、自動マージもされない。本文を直せば CI が動き直す。dependabot の PR は対象にしない。

大きな変更は、先に分け方を決めて、分けたものごとに Issue を作る。

### 0.1 残タスクと文書

- **残タスクは GitHub Issue だけで持つ**（2026-12-08 に docs/todo.md をやめた）。思いついたら Issue を作り、細かい手順・経過・決めたことも Issue に書く。決めることはラベル `question`、コードの構成は `architecture`
- **動きのない Issue**：14 日動きのない Issue には、毎日の見回り（`.github/workflows/stale-issues.yml`、`scripts/mark_stale_issues.py`。#160）が「見直し」のラベルとコメントを付ける。自動では閉じない。済んでいたら根拠を書いて閉じ、まだ要るなら今の状況を書く（書き込むと次の見回りで印が外れる）
- **大事なことを決めたら**、同じ PR で ADR を足す（[adr/](../adr/README.md)）。番号は `python3 scripts/next_adr_number.py` で決める（並行の PR が使った番号を避ける。重なると CI が落ちる）
- **設計やコードの構成を変えたら**、同じ PR で design/・architecture/ を今の形に直す（[docs/README.md](../README.md) の鮮度の決まり）。CI の「文書の鮮度」が確かめる（`scripts/check_docs_freshness.py`。#161）：

  | 変えたもの | 一緒に直す文書（どれか 1 つ） |
  | --- | --- |
  | 画面（clients/web/src/、entrypoints/api/） | 同梱の使い方（src/evertome/manual/）か docs/design/ |
  | 層の構成（src/evertome/ の .py を足す・消す・名前を変える、pyproject.toml） | docs/architecture/ |
  | 振る舞い（src/evertome/ の .py を変える） | docs/design/・docs/architecture/・docs/adr/・同梱の使い方 |
  | 開発の決まり（.github/、scripts/） | docs/development/ |

  tests/ と書き出したデータだけの変更は対象にしない。直す必要がないときは、PR の本文に `文書の変更なし：<理由>` を 1 行書く（理由が空なら通らない）
- **画面の見た目や手順を変えたら**、同じ PR で使い方の写真を撮り直す：`uv run python scripts/take_manual_photos.py`（画面をビルドしてから。ADR 0088）。作り物の本でチュートリアルを通して `src/evertome/manual/images/` に書き出すので、変わった写真だけをコミットする。手順が通らなければ止まるので、チュートリアルも直す。撮る場面はスクリプトの順（チュートリアルのあとに Changelog・Console Home・基盤のトップ）で、新しいページを足したらここにも足す。パッケージの中に直接書くと、撮っている最中に「古いコード」の知らせが写り込むことがあるので、`--out /tmp/photos` に撮ってから `src/evertome/manual/images/` に写す（直すのは #516）。使い方のページ・ボタン・場所の名前の書き落としは CI（`tests/docs/test_manual_coverage.py`。ADR 0087）が止める

## 1. コミットのメッセージ

```text
<type>(<scope>): <要約>

<本文（なくてもよい）>

<フッター（なくてもよい）>
```

- **type**：必ず書く。下の表から選ぶ。
- **scope**：なくてもよい。書くなら、変えた場所の名前（下の表）。
- **要約**：日本語で、何をしたかを 1 行で書く。「〜する」の形にする。
- **本文**：要約の後に 1 行空けて、理由や細かい変更を書く。
- **フッター**：本文の後に 1 行空けて書く。今は `Co-Authored-By:` などに使う。

### 1.1 type

| type | 使うとき |
| --- | --- |
| feat | 新しい機能を足す |
| fix | 不具合を直す |
| refactor | 振る舞いを変えずに、構成や書き方を変える |
| perf | 速くする・利用枠を減らす |
| docs | ドキュメントだけを変える |
| test | テストだけを足す・直す |
| ci | CI（.github/workflows）を変える |
| build | 依存（pyproject.toml・uv.lock・package.json）やビルドの仕組みを変える |
| chore | 上のどれにも当たらない片付け |

1 つの PR が 2 つの type にまたがるなら、PR を分ける（main のコミットは PR ごとに 1 つで、type も 1 つになるため）。PR の中のコミットの題は、最初のものを PR の題と同じにし、追いコミットは短くてよい。

### 1.2 scope

| scope | 場所 |
| --- | --- |
| workflow・application・adapters・entrypoints・common・domain | src/evertome/ の同じ名前のフォルダ |
| web | 画面（clients/web/） |
| genres | ジャンルの設定（移行の PR 5 から） |

### 1.3 互換性を壊す変更

books/ の保存の形や、コマンドの使い方のように、今ある本や使い方が動かなくなる変更は、type の後に `!` を付け、フッターに `BREAKING CHANGE:` と移行の仕方を書く。

```text
feat(adapters)!: books/ の book.json に形のバージョンを持たせる

BREAKING CHANGE: 古い本は初めて開いたときにバージョン 1 として読み、バージョン 2 に書き換える
```

### 1.4 例

```text
refactor(workflow): engine を workflow・adapters・application・common・entrypoints に分ける
feat(genres): 投資のジャンルの設定を足す
fix(book): 修正項目の判定が英語で書かれないようにする
docs: コードの構成の約束を docs/architecture.md に書く
ci: import-linter で層の向きを検査する
```

## 2. ブランチ名

```text
<type>/<Issue 番号>-<英語のケバブケース>
```

- type はコミットと同じもの。新しい機能は `feat/`（前に使っていた `feature/` はやめる）。
- 後ろは、Issue 番号と、何をするブランチかが分かる英語の短い名前にする（例：`docs/27-issue-workflow`、`feat/28-delete-book`、`fix/30-judge-language`）。Issue を作る前のブランチ（2026-11-16 より前）は番号がない。
- main から切り、1 つのブランチで 1 つの PR にする。

## 3. PR

- **タイトル**：1 節の形（`<type>(<scope>): <要約>`）。squash のマージで main のコミットの題になり、道具のバージョンもこの type で決まる。形は CI の「PR の決まり」が確かめる（`scripts/check_pr_rules.py`。#401）。題を直せば CI が動き直す。
- **本文**：何を変えたか、なぜか、どう確かめたか。最後に `Closes #番号` を書く。
- **ラベル**：`automerge` を付ける（列の順に CI を通して自動でマージする。0 節 6。止めたいときはラベルを外す）。
- **マージ**：CI が全部通ってからマージする（自動マージは squash で、ブランチも消す）。自動マージは GitHub Actions の GITHUB_TOKEN で動くので、そのマージの push では main の CI は動かない。main より遅れていない PR だけをマージするので、main に入る中身は PR の CI で確かめたものと同じ。

## 4. 出す前に確かめること

Python：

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
npm run check
npm run build
```

ビルドした画面（`clients/web/dist`）は git に入れない（`.gitignore`。[ADR 0090](../adr/0090-web-build-out-of-git.md)）。CI がビルドして Release `web-builds` に添付し、Mac のサーバーは起動するときに受け取る。手元で `npm run build` すると、サーバーはそのビルドを配る。画面のテスト（`tests/entrypoints/api/test_screen_*.py`）を手元で動かすときは、先に `npm run build` する（ビルドしていないと飛ばされる）。

クライアント（現在は Web 画面。[ADR 0108](../adr/0108-web-and-mcp.md)）は `clients/` の下に置き、サーバーのフォルダ（`src/evertome`）を名指ししない。読むのも書き出すのもしない（`tests/test_client_layout.py`。[ADR 0093](../adr/0093-clients-folder.md)）。

ファビコン（`clients/web/src/assets/icons/icon.svg`）を変えたら、`uv run python scripts/build_favicons.py` で `favicon.ico` と `apple-touch-icon.png` を作り直し、まとめて同じコミットに入れる（[ADR 0068](../adr/0068-app-favicon-book-and-loop.md)）。

設計資料のサイト（docs/site/）：クラス・グラフ・役・API（api/openapi.json と api/spectral.json の「まだの一覧」を含む。API リファレンスのページが使う）・モジュールを変えたら、`uv run python scripts/build_docs_data.py` で `docs/site/data/generated.js` を書き出し直し、同じコミットに入れる。流れ・シーケンス・状態の図（`docs/site/data/architecture.js`・`detailed.js`）は手で書いているので、振る舞いを変えたら合わせて直す。どちらも `tests/docs/test_docs_site.py` が、コードとずれていないかを確かめる。クラス図に出すクラスを足す・名前を変えたときは、`scripts/build_docs_data.py` のクラスの一覧（名前と、それがあるモジュール）も直す。

API（`src/evertome/entrypoints/api/`）を変えたら：

```bash
uv run evertome openapi          # api/openapi.json を書き出す
cd clients/web && npm run api:types      # 画面の API の型を作り直す
npx --yes @stoplight/spectral-cli@6.17.1 lint ../api/openapi.json --ruleset ../api/spectral.json
cd .. && python3 scripts/build_bruno_collection.py   # 手で試す要求の集まり（api/bruno/operations/）を作り直す
```

流れの例（`api/bruno/flows/`）は手で書いているので、道や本文の形を変えたら合わせて直す。`tests/scripts/test_bruno_collection.py` が、操作ごとの要求が約束とずれていないか、流れの例が実在する操作を呼ぶかを確かめる（#156、ADR 0085）。

約束の型（`src/evertome/contracts/delivery.py` の説明書き）を変えたら、`uv run evertome contract-schemas` で `contracts/` の JSON Schema を書き出し直す（#415）。Reading Room（`hrt-0522/reading-room`）は写しを持っているので、続けてそちらの写しも直す（違えば reading-room の CI が落ちる）。

## 5. API を変えるときの決まり

決まりの中身は [design/api.md](../design/api.md) の 2 節にある。抜けは人の注意ではなく CI で止める。

- 操作を足したら、当たる要件を [product/requirements.md](../product/requirements.md) の 3 節に書き、4 節の「API の操作から要件を引く」表に足す。表に載っていない操作は `tests/docs/test_requirements_api.py` が落とす（#226）
- 新しい操作は、はじめから送る中身と答えに Pydantic の型を付ける。`dict[str, Any]` は使わない（Spectral が落とす）
- 型を付けていない操作はもうない（#151 で `api/spectral.json` の `overrides` をなくした）。新しい操作ははじめから型を付け、`overrides` を足さない（足したら pytest が落とす）
- 型は `entrypoints/api/schemas/` に `ApiModel` を元にして書く。入れ子にも自由な形（`dict[str, Any]`・`JsonValue`）を置かない（pytest が落とす。例外は `schemas/common.py` の `FREE_FORM_SCHEMAS`）
- 型を付けた操作は Schemathesis（`tests/entrypoints/api/test_contract.py`）が自動で叩く。落ちたら約束（型・パターン）か実装のどちらかを直す。外すのは本当にループを動かす操作だけ
- 失敗は `ApiProblem(状態, code, detail)` で投げる（`entrypoints/api/problems.py`）。`code` は入口が分岐に使う
- 前のバージョンの呼び出し側を壊す変更は、CI の oasdiff が落とす。v1 を固めるまで（#148 まで）は、画面を同じ PR で直したうえで `api-breaking` のラベルを付ける
- 長い処理は仕事（202）にする。新しい入口のための近道（入口から application を直接呼ぶなど）を作らない
