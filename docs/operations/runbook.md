# 運用の手順

この文書は、道具（Evertome）を動かし続けるための今の手順を表す。コードや動かし方を変えた PR で一緒に直す。なぜそう決めたかは [adr/](../adr/README.md)、何を見てどうなったら知らせるかは [slo.md](slo.md)、起きた障害の記録は [incidents/](incidents/README.md) にある。画面の操作の細かいところは、同梱の使い方（[manual/index.md](../../src/evertome/manual/index.md)）に任せる。

## 決まり

- 本を作る操作はすべて画面から行う。ターミナルを使うのは、道具を更新したとき（取り込み・依存の入れ直し・サーバーの再起動）と、この文書の「止まったとき」の確かめだけ。
- ループは止めない（[never-stop.md](../design/never-stop.md)）。止まってよいのは、本人の Stop・最初の要件定義・人の確認だけ。利用枠が尽きたら戻る時刻まで待って続きから動き、モデルは自動で下げない。失敗が続いても止めずに通知だけ出す。
- 道具の更新で人を止めない。マージのあとの取り込みと再起動は、開発のセッションが Mac で実行する（本人は許可を押すだけ）。本人に頼むときは、下のコマンドを貼れる形で出す。

## 動いているもの

すべて本人の Mac の中で動く（配置の文書は #184）。

| もの | 何か | 場所・名前 |
|---|---|---|
| 画面のサーバー | 画面と API を出し、5 秒ごとに本を見回ってループを起こす・起こし直す | launchd のラベル `local.evertome.server`、`http://127.0.0.1:8765` |
| ワーカー | 仕事（要件定義やチャットの返事・公開・控えなど）を列から借りて動かす（#270） | launchd のラベル `local.evertome.worker`。動いていないと、画面の上にそう出る |
| ループのプロセス | 本 1 冊につき 1 つ。サーバーとは別のセッションで動くので、サーバーが落ちても動き続ける。動いているあいだは caffeinate で Mac を眠らせない | `python -m evertome loop --book books/<本> …` |
| 本のフォルダ | 本のファイル一式と実行の記録（[data.md](../design/data.md)） | `books/<本>/` |
| 本のバージョンの記録と控え | 本ごとの git。区切りのたびに記録し、非公開の GitHub リポジトリに送る（ADR 0030） | `books/<本>/.git` → `hrt-0522/book-<公開用の名前>` |
| 公開 | リリースを作り、GitHub の API で reading-room の Release に置き、望む状態を書き換える（テスト公開なら `preview` も進める）。Cloudflare Pages が reading-room を組み立てて出す（ADR 0028・0066・0106） | `books/.publish/releases/` → `hrt-0522/reading-room`（Release・`environments/*.json`・`preview`・`main`）→ Cloudflare Pages → `*.pages.dev` |
| ログインの提供元 | 外から開いた画面・CLI・アプリ・MCP のログイン。設定は Terraform（[identity-provider.md](identity-provider.md)） | Auth0 のテナント、設定は `infra/auth0/`、サーバーが読む設定は `~/Library/Application Support/Evertome/identity-provider.json` |

### 記録とログの置き場

| 見たいこと | 場所 |
|---|---|
| サーバーの出力とエラー | `logs/server.out`・`logs/server.err`（道具のリポジトリの下） |
| ループの出力 | `books/<本>/runs/loop.log` |
| 出した通知（通知センターに出なかったものも） | `books/<本>/runs/notifications.jsonl` |
| 本ごとの「動かしたいか・止めたいか」 | `books/<本>/runs/control.json` |
| 実行の状態・待ちの理由・トレース | `books/<本>/runs/<実行>/run.json`・`spans.jsonl`（画面の「実行」でも見られる） |
| 控えを送った時刻と最後の失敗 | `books/<本>/.git/textbook-creator-backup.json`（画面の本の「Settings」の「控え」でも見られる） |

## 起動・停止・再起動

初めて入れるときの手順は [README.md](../../README.md) の「インストール」にある。サーバーは Mac にログインすると launchd が起こし、落ちれば 60 秒あけて起こし直す。

```bash
# 動いているかを確かめる（"ok": true が返れば動いている）
curl -s http://127.0.0.1:8765/api/v1/health

# 再起動する（道具を更新したあと・おかしいとき）
launchctl kickstart -k gui/$(id -u)/local.evertome.server

# 止める（launchd から外す。次のログインまで起きない）
launchctl bootout gui/$(id -u)/local.evertome.server

# 止めたものを戻す
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.server.plist

# ワーカーを起こし直す・止める・戻す（ラベルが local.evertome.worker になるだけ）
launchctl kickstart -k gui/$(id -u)/local.evertome.worker
```

ワーカーを起こし直すと、そのとき動いていた仕事は失敗になる（画面でやり直す）。サーバーを起こし直しても、仕事は止まらない。道具を更新すると、ワーカーは手の空いたときに自分で止まり、launchd が新しいコードで起こし直す（ADR 0079）。

launchd の設定（plist）そのものを変えたとき（`ProcessType` など）は、kickstart では読み直されない。`uv run evertome launchd --write` で書き直し（サーバーとワーカーの両方を書く）、bootout してから、2 秒ほど待って bootstrap し直す（すぐに bootstrap すると失敗することがある。2026-12-12）。サーバーは `ProcessType` を `Interactive` にしている。指定がないと macOS がディスクと CPU を絞り、本の一覧に 10 秒ほどかかった（#294）。

サーバーを再起動しても、ループのプロセスは止まらない。ループを止めるのは画面の Stop だけ（ノードの切れ目で止まる）。Mac を再起動したときは、ログインしたあとに見回りが、終わっていない実行を続きから動かす。

## 道具を更新する

道具のコードは、PR → CI → 自動マージ → main で変わる（[contributing.md](../development/contributing.md) 0 節）。Mac の手元は自動では変わらないので、マージのあとに取り込む。

1. Mac で取り込み、依存を入れ直し、サーバーを起こし直す。

   ```bash
   cd ~/Private/Tech/Dev/evertome && git pull && uv sync && launchctl kickstart -k gui/$(id -u)/local.evertome.server
   ```

   サーバーは起動するときに、ソースに合うビルドした画面を Release から受け取る（[ADR 0090](../adr/0090-web-build-out-of-git.md)）。まだ添付がなければ前の画面のまま動き、ログに「まだ Release にありません」と出る。あとで `uv run evertome web install` で入る。
2. 画面のページを読み込み直す。サーバーを起こし直し忘れていると、どのページにも「古いコードで動いています」と再起動のコマンドが出る（10 秒ごとに確かめる）。
3. ループが動いている本は、帯に「このループは、道具を更新する前の古いコードで動いています」と出る。「新しいコードで続きから動かす」を押すと、ノードの切れ目で止めて、新しいコードで続きから動かす。急がない更新なら、押さずに次の実行から新しいコードにしてもよい。
4. 更新でグラフの形が変わったときは、同じ実行の続きからは動かせない。実行と修正のフェーズなら、ループが前の実行を閉じて新しい実行を自動で始める（合格した章・直した項目はやり直さない）。計画と仕上げのフェーズなら、前の実行を「失敗」にして通知を出すので、本のトップで Start を押す。

道具のバージョンの付け方と、何が変わったかの知らせ方は [releases.md](../development/releases.md) にある。

### 更新を戻す

main に入った変更で道具が壊れたときは、その PR を戻す PR（`git revert`）を作り、同じ流れでマージして、上の 1〜3 をやり直す。手元だけを前のコミットに戻す（`git checkout <コミット>`）のは、戻す PR がマージされるまでのつなぎにだけ使う。戻したら、障害として記録する（[incidents/](incidents/README.md)）。

### 道具のフォルダを動かす・名前を変える

常駐の登録（plist）とアプリの依存（`.venv`）は、フォルダの場所を中に書いている。フォルダを動かしたら、両方を作り直す。本（`books/`）はフォルダの中にあるので一緒に動く。公開は GitHub の API だけで行う（ADR 0106）ので、Reading Room の写しは要らない。2026-12-13 に `textbook_creator` から `evertome` に変えたとき（[ADR 0075](../adr/0075-rename-to-evertome.md)・#449）の手順：

```bash
launchctl bootout gui/$(id -u)/local.evertome.server; launchctl bootout gui/$(id -u)/local.evertome.worker; sleep 2
mv ~/Private/Tech/Dev/textbook_creator ~/Private/Tech/Dev/evertome
cd ~/Private/Tech/Dev/evertome && git remote set-url origin https://github.com/hrt-0522/evertome.git && git pull && rm -rf .venv && uv sync && uv run evertome launchd --write
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.server.plist; launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.worker.plist
```

止めてから動かす（動いたまま動かすと、ループが古い場所に書く）。bootout と bootstrap の間は 2 秒あける（すぐだと黙って失敗する）。動かしたあと、Claude のデスクトップアプリでつないだフォルダも新しい場所でつなぎ直す。

## 本の控え

人は何もしなくてよい。区切り（ループの前後・要件書と設計書の確定・章の試行の結果・修正項目の結果・公開）のたびに、道具が本のフォルダを記録し、控えのリポジトリの main に送る。送るのは Mac の git の認証で、パスワードを聞かれると止まるので聞かずに失敗させる。

| こんなとき | すること |
|---|---|
| 新しい本 | 作るときに、道具が Mac の gh で非公開の `book-<公開用の名前>` を作り、送り先にする |
| 控えの先がない本 | 本の「Settings」の「控え」で「控えのリポジトリを作る」を押す。gh がなければ `brew install gh && gh auth login` のあと押し直す |
| 送れない（画面に理由と、まだ送っていない記録の数が出る） | 理由を読んで直す（多いのは git の認証切れ・ネットワーク）。直したら「今すぐ送る」。記録は手元に残っているので、なくならない |
| 本を前の状態に戻したい | 戻す画面はまだない（#124）。Stop して止まったのを確かめてから、本のフォルダで git を使う |

クラウドの開発環境の gh では新しいリポジトリを作れない（権限が足りない）。控えのリポジトリは Mac の gh で作る。

## 公開

画面の公開のページ（Releases）で「テスト公開」→ 確認用の URL で見る →「公開」の順に押す。テスト公開は本のバージョンから今の道具でページ・CSS・図を組み直してリリースを作り、公開はテスト公開に出ているリリースを作り直さずに上げる（#319）。ループが動いていても止めずに、最後に記録したバージョンから作る（#318）。「公開」のボタンの下には、上げるもの（テスト公開に出ている本のバージョン）の条件として、脇に置いた章・まだの章・仕上げが済んだかと機械の採点が並ぶ（#321。見せるだけで止めない）。おかしな本を出してしまったら、同じ欄の「前に出したものに戻す」のボタンで前のリリースに戻す。出した記録は `books/.publish/deployments.jsonl`、リリースは `books/.publish/releases/`。最初の設定（公開用リポジトリ＝reading-room と、Mac の gh のログイン）は同梱の使い方の [guides/publish.md](../../src/evertome/manual/guides/publish.md) にある。Cloudflare Pages のプロジェクトは reading-room の Terraform（`infra/cloudflare/`、GitHub Actions の「Infra」）が作る。

| こんなとき | すること |
|---|---|
| GitHub が断った（401・403） | Mac で `gh auth status` を見て、切れていれば `gh auth login`。押し直す |
| リリースは置けたが、一覧を書けなかった | 一覧は元のまま。押し直す（リリースは置き直さない） |
| テスト公開の一覧は書けたが、`preview` を進められなかった | 押し直す（一覧は同じなので書き直さず、`preview` だけ進める） |
| CSS を作れなかった | 何も出していない。画面の理由を読み、書き出しの道具（Tailwind の CLI）を確かめる |
| 公開したのにサイトが変わらない | 1〜2 分待つ。変わらなければ Cloudflare のダッシュボードで、そのブランチ（`preview` か `main`）のデプロイ（`reading-room pages-build`）が失敗していないかを見る |
| 公開したものを取り下げたい | 取り下げる画面はない。reading-room の `environments/*.json` からその本の行を消して main にコミットする（テスト公開なら `preview` も進める）。Pages が組み立て直す |

## 道具のリポジトリを公開リポジトリにするとき

公開すると、今の中身だけでなく全部のコミットの履歴が見えるようになる（#426）。

1. 全部の履歴を gitleaks などで検査する（2026-12-12 に全 276 コミットを検査済み。見つかったのはテスト用の偽の値だけ）
2. Settings → Code security で、secret scanning と push protection を有効にする
3. Settings → Actions → General の「Approval for running fork pull request workflows」を「Require approval for all external contributors」にする
4. self-hosted runner は使わない（フォークの PR のコードが、その機械で動きうるため）

自動マージの列は、フォークから来た PR をラベルがあっても進めない（`scripts/automerge_queue.py`）。外の人の PR は、人が中身を見てからマージする。

## 止まったとき・おかしいとき

まず画面の本のトップの帯（札と「最後の知らせ」）と、実行の概要の「今ここ」「最近の出来事」を見る。たいていはそこで分かる。

| 起きていること | 見分け方 | すること |
|---|---|---|
| 画面が開かない | `curl -s http://127.0.0.1:8765/api/v1/health` が返らない | 再起動のコマンドを打つ。それでも起きなければ `logs/server.err` の最後を見る（多いのは、`uv sync` をしていない・依存の入れ損ない） |
| 利用枠の上限で待っている | 札が「上限待ち」、理由に戻る時刻 | 何もしない。戻る時刻に続きから動く。1 時間より長い待ちは通知が来る。モデルを下げて急がせることはしない |
| アプリのログインが切れた | 札が「上限待ち」、理由にログインのこと。1 回目から通知が来る | 本の一覧の「アプリのログイン」で `claude setup-token` のトークンを入れ直す。10 分以内に続きから動く |
| 戻る時刻が分からない待ちが続く | 同じノードで続けて動けない（6 回ごとに通知） | 止めずに待ち続けている。`runs/loop.log` と実行のトレースで、本当に利用枠かを確かめる。利用枠でないなら障害として記録し、Issue にする |
| 実行が失敗した | 札が「失敗」。通知が来る | 実行の概要の「最近の出来事」を「注意」にしてエラーを読む。原因を直してから Start。道具の不具合なら Issue を作り、障害として記録する |
| グラフの形が変わったと出る | 道具を更新したあと | 上の「道具を更新する」の 4 |
| ループが落ちた | 見回りが 60 秒あけて起こし直し、続きから動く | 何もしない。何度も落ちるなら `runs/loop.log` の最後を見て Issue にする |
| 章が上限まで不合格で脇に置かれた | 章が要確認。仕上げの「あなたが確認」にまとまる | ループはほかの章を進めている。止めない。直したいところを修正項目にする |
| Stop したのに止まらない | 帯が「止めています」 | ノードの切れ目で止まるので待つ（長いセッションだと数十分） |
| 道具の更新を取り込んだのに古いまま | どのページにも「古いコードで動いています」 | サーバーを再起動し、帯の「新しいコードで続きから動かす」を押す |
| Mac のディスクが足りない | 書き込みの失敗。`books/` が大きい（実行の記録が多くを占める） | 消すのは戻せないので、消す前に本人に確かめる。消す決まりは観測の基盤で決める（[data.md](../design/data.md) の「残す期間」） |

本人の作業や道具の不具合で、本づくりが半日以上止まった・本のデータが失われかけた・間違ったものを公開した、のどれかが起きたら、[incidents/](incidents/README.md) に振り返りを書く。

## トレースを外の道具で見る

画面のサーバーの環境変数に `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318` を入れて起こし直すと、サーバーと、そこから起こすループのトレースを OTLP（HTTP）で送る（#334）。受け手は手元の Collector や Phoenix。止めるには変数を消すか `OTEL_SDK_DISABLED=true` にする。送り先がなくても `runs/<実行>/spans.jsonl` はいつも書くので、画面はこれまでどおり見られる。

## 未決事項と推奨

| 未決 | 推奨 | 決める時期 |
|---|---|---|
| 道具の更新を人の手から外すか | サーバーが main の更新を見つけ、取り込み・`uv sync`・ノードの切れ目での起こし直しを自分でする形にする。CI を通った main だけを取り込み、失敗したら前のコミットに戻して通知する | 本人の返事しだいで Issue を作る |
| 実行の記録の控え | `runs/` は git に入らず控えもない。観測の基盤でトレースの置き場を移すときに、控えと残す期間を一緒に決める | 観測の基盤の移り方の 3（[observability.md](../design/observability.md)） |

## 出典

- [entrypoints/launchd.py](../../src/evertome/entrypoints/launchd.py)・[entrypoints/cli.py](../../src/evertome/entrypoints/cli.py)（launchd の設定と再起動のコマンド）
- [generation/application/supervisor.py](../../src/evertome/generation/application/supervisor.py)（見回り・起こし直し・古いコードの見分け）
- [workflow/runtime/limits.py](../../src/evertome/workflow/runtime/limits.py)（利用枠の待ちと通知）
- [generation/adapters/versioning/git_versioning.py](../../src/evertome/generation/adapters/versioning/git_versioning.py)（控え）、[delivery/adapters/reading_room.py](../../src/evertome/delivery/adapters/reading_room.py)（公開）
- [#194](https://github.com/hrt-0522/evertome/issues/194)
