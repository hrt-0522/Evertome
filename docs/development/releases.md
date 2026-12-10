# リリースとバージョン

この文書は、道具（Textbook Creator）の変更がどう本人の Mac に届くか、何にバージョンを付けるか、何が変わったかをどう残し知らせるかを表す。決まりを変えた PR で一緒に直す。コミットとブランチと PR の書き方は [contributing.md](contributing.md)、Mac での取り込みの手順は [operations/runbook.md](../operations/runbook.md) の「道具を更新する」にある。

## 今の届け方

道具は「main がいつでも出せる」形で育てている。決まったリリースの日はない。

1. Issue ごとに 1 つの PR（1 コミット、Conventional Commits）を作る
2. CI が全部通ると自動で squash でマージされ、main に入る（[contributing.md](contributing.md) 0 節）
3. 本人の Mac で取り込み、サーバーを起こし直す（[runbook.md](../operations/runbook.md)）。取り込むまで、Mac の道具は前のままで動く
4. 動いているループは、帯の「新しいコードで続きから動かす」を押したときか、次の実行から新しいコードになる

つまり今は、**main に入ったコミットがそのままリリース**で、道具のバージョンはコミットの ID で見分けている。`pyproject.toml` の `version`（0.1.0）は、作ったときのまま一度も上げておらず、タグも GitHub の Release もない。

## バージョンが付くもの

道具の中には、別々の理由で変わるバージョンがいくつもある。混ぜると「何が変わったから何が動かなくなったか」が分からなくなるので、分けて持つ。

| もの | 今のバージョン | いつ上げるか | 上げるとどうなるか |
|---|---|---|---|
| 道具 | コミットの ID（`pyproject.toml` の値は使っていない） | main に入るたび | 取り込んで起こし直すと新しいコードになる |
| API | URL の `/api/v1`（[design/api.md](../design/api.md) 2 節） | 呼び出し側を壊す変更のとき（v1 を固めるまでは `api-breaking` のラベル。#148） | 新しい大きなバージョン（v2）を並べて出す |
| グラフの形 | フェーズごとの `VERSION`（例：仕上げは 3） | ノードや辺を変え、前の実行の続きからは動かせなくなるとき | 続きから動かせない実行を閉じる（実行・修正は新しい実行で始め直す。計画・仕上げは失敗にして通知する） |
| 本のファイルの形 | ない（欠けた項目を既定値で補って読む。[design/data.md](../design/data.md)） | ― | 互換を壊す変更はコミットに `!` と `BREAKING CHANGE:` を付け、移し方を書く（[contributing.md](contributing.md) 1.3 節） |
| 設定（指示・モデル・上限など） | ない（これから。[design/observability.md](../design/observability.md) の約束 1） | 指示の文面・モデル・上限・スキル・分野の設定のどれかが変わったとき | 評価で設定どうしを比べられる |
| 本 | 本ごとの git のコミット（ADR 0030） | 区切りのたび（道具が自動で） | 控えのリポジトリに送られる |
| 要件書・設計書 | `vNNN.json` の番号 | 本人が要件書を確定したとき・計画が設計書を確定したとき | 下流のフェーズが新しい番号を読む |

## 道具のバージョンの付け方

[Semantic Versioning 2.0.0](https://semver.org/lang/ja/) の番号を、コミットの type から自動で決めて、git のタグにする（[ADR 0042](../adr/0042-semver-tags-and-github-releases.md)）。仕組みはまだなく、#237 で作る。

- **上げ方**：前のタグからのコミットに `!`（`BREAKING CHANGE:`）があればいちばん上、`feat` があれば真ん中、`fix`・`perf` があればいちばん下を上げる。`docs`・`test`・`ci`・`build`・`chore`・`refactor` だけなら上げない（リリースしない）。
- **1.0.0 の前**：API の v1 を固めるまで（#148）は 0.y.z のまま。互換を壊す変更は真ん中（y）を上げる。v1 を固めたら 1.0.0 にする。API の大きなバージョンと、道具の大きなバージョンをそこでそろえる。
- **いつ付けるか**：main にマージされ、上げるべきコミットが入ったら、CI がそのたびにタグと GitHub の Release を作る。人の手でリリースの PR をマージする形（release-please など）にはしない。本人を止めないため。
- **番号の正本はタグ**：`pyproject.toml` に番号を書き込むと、CI が main にコミットし直すことになり、自動マージの流れとぶつかる。番号はタグから読む（hatchling の `hatch-vcs` で、ビルドのときに git のタグから決める）。
- **道具のバージョンの印**：観測の `service.version`（[observability.md](../design/observability.md) の約束 1）は、`git describe` の形（例：`0.4.2-3-gabc1234`。タグ・その後のコミット数・コミットの ID）にする。タグのない間のコミットでも、どのコードで動いたかが 1 つに決まる。

理由：今の「コミットの ID だけ」だと、2 つのバージョンのどちらが新しいか、その間に互換を壊す変更があったかが、ID からは分からない。番号を type から機械で決めれば、決まりを人の注意に頼らずに済む（コミットの形は CI がもう確かめている）。

## 変更の記録

| 記録 | 何を書くか | どう作るか |
|---|---|---|
| GitHub の Release | 道具のバージョンごとの変更：新しい機能・直した不具合・互換を壊す変更と移し方 | タグを作る CI が、前のタグからのコミットの要約を type ごとに並べて作る（手で書かない）。PR と Issue へのリンクが付く |
| [history.md](../history.md) | 大きな流れ（動かし方や人の関わり方が変わった時期） | 人が書き足す。バージョンごとの細かい変更は書かない |
| [adr/](../adr/README.md) | なぜそう決めたか | 大事なことを決めた PR で足す |

リポジトリに `CHANGELOG.md` は置かない。GitHub の Release を変更の記録の正本にする（[ADR 0042](../adr/0042-semver-tags-and-github-releases.md)）。理由：CHANGELOG.md を CI が書き足すと main へのコミットが要り、上と同じく自動マージの流れとぶつかる。コミットの要約がもう日本語で 1 行にそろっているので、並べるだけで読める記録になる。

## 更新の知らせ方

| 今 | これから（推奨） |
|---|---|
| 取り込むまで、Mac には何も知らせない | 新しいリリースのタグができたら、画面のサーバーが見つけて知らせる |
| 取り込んだのに起こし直していないと、どのページにも「古いコードで動いています」と再起動のコマンドが出る | 起こし直したら、画面に「何が変わったか」（Release の中身）を一度だけ出す |
| 動いているループは、帯に「古いコードで動いています」と出る | 互換を壊す変更・グラフの形が変わる変更を含むときは、取り込む前にそう出す |

道具の取り込みそのものを人の手から外す（サーバーが main の新しいリリースを見つけて、取り込み・`uv sync`・ノードの切れ目での起こし直しを自分でする）かは、[runbook.md](../operations/runbook.md) の未決事項にある。外すときは、取り込む単位を「main のコミット」ではなく「リリースのタグ」にする。docs だけの変更で起こし直さずに済み、戻すときもタグを 1 つ戻せばよいため。

## 移り方

1〜2 は #237 で行う。

1. `hatch-vcs` で番号をタグから読むようにし、今の main に `v0.1.0` のタグを付ける
2. main へのマージのたびに、コミットの type から次の番号を決めてタグと Release を作る CI を足す
3. `service.version` を `git describe` の形で観測の記録に付ける（観測の移り方の 1〜2 と一緒に）
4. 画面のサーバーが新しいタグを見つけて知らせる。取り込みを自動にするなら、同じところで行う

## 未決事項と推奨

| 未決 | 推奨 | 決める時期 |
|---|---|---|
| 取り込む単位 | 取り込みを自動にするなら、リリースのタグごと | 取り込みの自動化の Issue と一緒に |
| 本のファイルの形のバージョン | 分野の設定を作るときに付ける（#133） | #133 |

## 出典

- [Semantic Versioning 2.0.0](https://semver.org/lang/ja/)、[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/)
- [hatch-vcs](https://github.com/ofek/hatch-vcs)
- `pyproject.toml`（version 0.1.0）、[application/phases/finish/graphs.py](../../src/textbook_creator/application/phases/finish/graphs.py) ほかのグラフの `VERSION`、[workflow/runtime/runner.py](../../src/textbook_creator/workflow/runtime/runner.py)（`GraphVersionChanged`）
- [#197](https://github.com/hrt-0522/textbook-creator/issues/197)
