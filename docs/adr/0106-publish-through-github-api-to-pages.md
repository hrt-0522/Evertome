# 0106. 公開は GitHub の API だけで行い、Cloudflare Pages が reading-room を直接組み立てる

- 日付：2026-12-15
- 状態：採用（#417）。[0066](0066-split-reading-room-repository.md) の「置き場は本ごとの控えの GitHub Release」「組み立てと push は Mac の Reading Room の手元の写しで」を改める

## 状況

[0066](0066-split-reading-room-repository.md) のあと、公開はこう動いていた。Evertome（Mac）は Reading Room の手元の写し（`~/Private/Tech/Dev/reading-room`）で望む状態を書き換え、`reading-room deploy` で組み立てる。組み立てたサイトは別のリポジトリ `hrt-0522/textbook_site` に push され、Cloudflare Pages はその textbook_site を配っていた。リリースは Mac の `books/.publish/releases/` にしかなかった。

2026-12-15、すべての本のテスト公開が止まっていた。12/13 の切り替え（#430）で、textbook_site に出ていた本を望む状態に書き写さなかったため、`deploy` の安全装置が「ほかの本が消える」と判断して止めていた。本人は次のように言った。

- サイトは reading-room なのに、配っているのは textbook_site という形が分かりにくい。「Pages が Reading Room を直接配るのがいい」
- 「できるだけ Mac のローカルフォルダに依存したくない」
- 「デプロイのパイプラインはできるだけプログラムで解決する」

## 決定

- **Cloudflare Pages は reading-room を直接見て組み立てる**（reading-room の [ADR 0003](https://github.com/hrt-0522/reading-room/blob/main/docs/adr/0003-pages-builds-from-releases.md)）。`main` への push で本番（`environments/production.json`）、`preview` への push でテスト公開（`environments/staging.json`）。Pages のプロジェクトは reading-room の Terraform で書く
- **リリースは reading-room の GitHub Release に置く。** タグは `release-<release_id の頭 12 文字>`、添付は `<release_id>.tar`。0066 の「本ごとの控え（`book-<名前>`）の Release」はやめる。Pages が読む鍵を reading-room の 1 つに絞れるため
- **Evertome は GitHub の REST API だけで公開する**（`delivery/adapters/reading_room.py`）。テスト公開・公開・戻すのたびに：
  1. Release を作り（なければ）、tar を添付する（あれば置き直さない。大きさが違えば上げ直す）
  2. main の望む状態のファイルの、その本の行だけを書き換えてコミットする（contents API。同じなら何もしない。書く直前にほかのコミットが入ったら読み直す）
  3. テスト公開なら、`preview` のブランチを main のそのコミットに進める（早送りだけ）
- 鍵は Mac の gh のログイン（`gh auth token`）。ほかの値を使うときは `EVERTOME_GITHUB_TOKEN`
- Mac の Reading Room の手元の写し（`EVERTOME_READING_ROOM_DIR`）・`reading-room deploy`・textbook_site は使わない
- 公開の設定の「公開用リポジトリ」は reading-room を指す（`https://github.com/hrt-0522/reading-room`）。「サイトの URL」は新しい Pages のプロジェクトの URL

## 理由

- 出ているサイトの正体が「reading-room のこのコミット」1 つで決まり、図に描くと 1 本の線になる。望む状態のコミットがそのまま配布の記録
- Mac に要るのは gh のログインだけになる。組み立ても、手元の写しも、git の push の認証も要らない。Mac を作り直しても、公開の仕組みは GitHub と Cloudflare に残る
- 書き換えるのは 1 ファイルの 1 行なので、git の操作（clone・checkout・commit・push）より API の 1 回のほうが短く、途中で止まったときの片付けもない（1 で失敗すれば望む状態は元のまま）
- 「静的サイトのリポジトリを Pages につなぐ」は定番の形で、説明が要らない

## ほかの案

- **今の形を直して続ける**（textbook_site に出ている本を望む状態に引き継ぐ。reading-room #17）：止まった公開はすぐ動くが、分かりにくさと Mac への依存は残る。本人が新しい形を選んだので取りやめた
- **Mac から Cloudflare に直接上げる（wrangler pages deploy）**：組み立てが Mac に残り、Mac に Cloudflare の鍵が要る
- **Evertome が reading-room を git で clone して push する（手元の写しを Evertome の置き場に持つ）**：Mac のフォルダに頼らない点は同じだが、1 行のためにリポジトリ全体を扱う。API で足りる
- **リリースを本ごとの控えの Release に置く（0066 のまま）**：本ごとにリポジトリが分かれ、Pages の鍵が全部の控えを読める必要がある

## 結果

- テスト公開は、Pages が `preview` を組み立て終えたときに見える（ボタンの完了より 1〜2 分遅れる）。画面の完了は「GitHub に置いた」まで
- テスト公開でも main にコミットするので、Pages は本番も組み立て直す（`production.json` は変わらないので中身は同じ）
- GitHub の Release の古いものを消す決まりは、あとの Issue（今は Mac の置き場だけ、出ているものと前の 5 つを残す）
- 公開の先への変更に PR とレビューを必須にする（reading-room #4）なら、main に直にコミットする今の形を、PR を作る形に替える
- 文書：[docs/design/delivery.md](../design/delivery.md)、マニュアル（公開・設定・困ったとき）、[docs/operations/runbook.md](../operations/runbook.md)

## 出典

- [#417](https://github.com/hrt-0522/evertome/issues/417)、reading-room [#3](https://github.com/hrt-0522/reading-room/issues/3)・[#17](https://github.com/hrt-0522/reading-room/issues/17)・[#19](https://github.com/hrt-0522/reading-room/issues/19)
- 2026-12-15 本人の言葉（上の「状況」）
- GitHub の REST API：[Releases](https://docs.github.com/en/rest/releases/releases)・[Release の添付](https://docs.github.com/en/rest/releases/assets)・[ファイルの中身](https://docs.github.com/en/rest/repos/contents)・[参照](https://docs.github.com/en/rest/git/refs)
