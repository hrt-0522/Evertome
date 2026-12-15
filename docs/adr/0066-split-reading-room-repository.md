# 0066. Reading Room を別のリポジトリにし、本はリリースで受け取って組み立てる

- 日付：2026-12-12
- 状態：採用（#410。本の渡し方は 2026-12-12 に本人が「組み立てるときに写す」を選んだ）。[0047](0047-split-delivery-platform.md) の「トップのページと公開用リポジトリは TC の配布が持つ」を改める。リリースの置き場と出し方（本ごとの控えの Release・Mac の手元の写しで組み立てる）は [0106](0106-publish-through-github-api-to-pages.md) で改めた

## 状況

配布の基盤（[0047](0047-split-delivery-platform.md)）は、TC の中のモジュール `delivery/` として分けた。けれども配布用のサイト Reading Room の中身（トップのページ・見た目・`_headers`・`robots.txt`・本の一覧）は、今も TC のコード（`delivery/adapters/top_page.py`・`git_publisher.py`）が書いている。組み立てたサイトは `hrt-0522/textbook_site` に push し、Cloudflare Pages が配る。

困っていること：

- サイトの見た目やファビコンを直すのに、本を作る道具のリリースが要る。変わる理由も時期も違うものが、同じリポジトリ・同じリリースに乗っている
- `textbook_site` には組み立てたあとの HTML しかなく、それを作ったコードがどれかは TC の履歴をたどらないとわからない
- これから TC 以外（ほかのアプリや、分野ごとの道具）が作るものを並べたくなっても、TC の中にサイトがあると受け入れられない

本人は 2026-12-12 に「さすがに分けた方がいい」「Mac では dev フォルダの直下（textbook_creator と同じ階層）に置く」「GitHub 上も分ける」「TC の books の中のサイトフォルダが Reading Room 内にあればいい。コピーするようにしたらいい」と言った。

## 決定

### 1. 新しいリポジトリ `hrt-0522/reading-room` を作る

- Mac では `~/Private/Tech/Dev/reading-room`（`textbook_creator` と同じ階層）
- `textbook_site` は元のリポジトリにしない。組み立てたサイトの置き場（出力）として当面残し、Reading Room が Cloudflare Pages に直に出せるようになったら書庫（archive）にする
- 名前の Reading Room は仮の名前。GitHub のリポジトリは名前を変えても前の URL から転送されるので、決まったら変えればよい

### 2. 本のサイトは「リリース」で受け取り、組み立てるときに写す

本人の「コピーする」は、そのとおりにする。違うのは**写す先**で、Reading Room の git（コードの置き場）には入れず、組み立てるときの作業場所に写す。

```text
TC（作る側）                        Reading Room（並べて配る側）
books/<本>/ の記録した                git に入れるもの：
本のバージョン                          トップ・見た目・ファビコン・_headers・robots.txt
   │ 組み直してリリースを作る             environments/staging.json   … 本ごとにどのリリースか
   ▼                                   environments/production.json
リリース（約束 5）──置き場に置く──▶ 組み立て：置き場からリリースを引いて指紋を確かめ、
  サイト一式＋manifest.json             dist/<公開用の名前>/ に写し、トップを作る（git に入れない）
  名前＝中身の指紋                              │
                                              ▼
                                        Cloudflare Pages
```

- Reading Room の git に入るのは「どの本の、どのリリースを出すか」という短い一覧（望む状態）だけ。本の HTML・CSS・図の画像は入れない
- リリースの置き場は、作る側も配る側も持ち主でない共通の置き場にする（下の 4）

### 3. 出す・上げる・戻す・配布の記録は Reading Room が持つ

| | TC が持つ | Reading Room が持つ |
| --- | --- | --- |
| 作る | 本のバージョンからリリースを作り、置き場に置く | ― |
| 望む状態 | 変えてほしいと頼む（画面のボタン） | `environments/*.json` に持つ。変えるのは Reading Room の git のコミット |
| 承認 | 人がボタンを押す（今） | 公開の先への変更を受け付ける決まり（今は TC からのコミット。のちに PR とレビューを必須に） |
| 上げる・戻す | 頼む | テスト公開の一覧の値を公開の一覧に写す（上げる）・前の値に戻す（戻す） |
| 配布の記録 | 読むだけ（画面に出す） | `environments/*.json` の git の履歴と、出した 1 回の記録 |
| トップ・見た目・ファビコン・`_headers`・`robots.txt` | 持たない | 持つ |
| 本のページの組み方 | 持つ | 持たない（受け取ったものを書き換えない） |

押す・引く：TC は**押す**（リリースを置き場に置く、望む状態を変えるコミットを作る）。Reading Room は**引く**（望む状態を読み、置き場からリリースを引いて組み立てる）。望む状態を git に置き、出す仕組みがそれに合わせる形（GitOps）にする。

画面の操作はこれまでどおり TC の画面から（本人の決まり「本を作る操作はすべて画面から」）。ボタンの意味（0047・2026-12-11 に本人が選んだもの）も変えない。変わるのは、ボタンの先で動くものが TC の中の公開用リポジトリの写しから、Reading Room への頼みに替わること。

### 4. リリースの置き場は、本ごとの控えのリポジトリの GitHub Release にする（推奨）

- 本の控え `book-<名前>`（非公開。[0030](0030-per-book-git-history.md)）に、リリースごとに Release を作り、tar を添付する。タグは `release-<指紋の頭 12 文字>`
- Mac の外（Cloudflare Pages の組み立て）からも引けるので、Reading Room の組み立てを Mac から切り離せる
- 当面（移り方の 1〜3）は、置き場の口（`ReleaseStore`）の実装を手元のフォルダのまま使う。置き場を `books/` の外に出すことは 0047 の残りのまま

### 5. 約束 5 は JSON Schema で渡す

- TC は約束 5 の型（`contracts/delivery.py`）から JSON Schema を書き出し、`contracts/release-manifest.v1.schema.json` として TC のリポジトリに置く。型と食い違えば TC のテストが落ちる
- Reading Room は TC を import しない。その JSON Schema の写しを持ち、受け取った説明書きを確かめる。写しが TC と違えば Reading Room の CI が落ちる
- 約束 5 に「本のサイトの決まり」を書き足す：中身は `<公開用の名前>/` の下だけで完結する。外のサイトの読み込みや埋め込みのスクリプトを使わない（サイト全体の CSP に合わせる）。`/favicon.ico` などサイトの根のファイルは Reading Room が出す

### 6. ファビコンは Reading Room に置く

`reading-room/public/` に置き、サイトの根（`/favicon.ico`・`/favicon.svg`・`/apple-touch-icon.png`）から出す。本のページは `/favicon.ico` を自分で持たない（ブラウザはサイトの根の `/favicon.ico` を探すので、本のページにも出る）。

## 理由

- **作るものと出すものを分けるのは、配布の基本。** 組み立てた HTML をコードのリポジトリに写して入れると、コードと生成物が混ざり、git の履歴が本の中身の大きさ（1 冊数十 MB）で膨らむ。さらに、指紋で名前を付けたリリース（約束 5）と、git に写したファイルの 2 つが「出ているもの」を名乗り、どちらが正しいかがわからなくなる。Reading Room の git には「どのリリースか」だけを書けば、出ているものの正体は指紋 1 つで決まる
- **出す・戻す・承認を、並べて配る側が持つのは、複数の作り手を受け入れるサイトの普通の形。** 社内の文書サイトや、部品ごとに別のチームが作る画面（マイクロフロントエンド）では、作り手は成果物を置き場に置くだけで、どのバージョンを出すかはサイトの側の一覧（import map など）で決める。作り手が自分で公開の先を書き換える形だと、作り手が 2 つになった時点で、記録と戻し方が作り手の数だけできる
- **望む状態を git に置くと、記録・承認・戻すが git の仕組みで済む。** 誰がいつ何を出したかはコミットの履歴、承認は PR のレビュー、戻すはコミットを戻すこと。自前の記録（`deployments.jsonl`）を作り込まなくてよい
- **新しいリポジトリにするのは、`textbook_site` の履歴が組み立てたあとの HTML だから。** そこへコードを足すと、コードの履歴と生成物の履歴が混ざる。出力の置き場としての役目は、Cloudflare Pages に直に出すまで残す
- **約束を JSON Schema で渡すのは、別のリポジトリが Python の型を import できないから。** 言語に依らない形で、TC と Reading Room の両方の CI が同じ写しを確かめる（作り手と受け手の両方で守る契約テスト）

## ほかの案

- **本のサイトを Reading Room の git に写して入れる**（本人の最初の案をそのまま読んだ形）：仕組みは単純で、Reading Room のリポジトリを開けば中身が見える。けれども上の理由のとおり、コードと生成物が混ざり、リリースと二重になり、8 冊で数百 MB の履歴が Reading Room に積もる。やめた
- **`textbook_site` を元のリポジトリに育てる**：Cloudflare Pages のつながりをそのまま使えるが、履歴が生成物で、コードの置き場に向かない。やめた
- **出す・戻す・記録を TC に残し、Reading Room は組み立てるだけにする**：今の `delivery/` のコードを多く残せる。けれども望む状態の持ち主が TC になり、TC 以外の作り手を受け入れられない。やめた
- **リリースの置き場を Cloudflare R2 や S3 にする**：エンタープライズの成果物の置き場に近い。けれども新しいアカウントと鍵の管理が増える。GitHub Release で足りなくなったら（大きさ・回数）、置き場の口の実装を替える

## 結果

- TC から消えるもの：`delivery/adapters/top_page.py`・`git_publisher.py`、`books/.publish/repo`（公開用リポジトリの写し）、配布の記録の持ち主の役目
- TC に残るもの：リリースを作る（生成）、置き場に置く、Reading Room に望む状態の変更を頼む口、公開の条件の欄、画面のボタン
- Reading Room に移るもの：トップのページ・見た目・`_headers`・`robots.txt`・本の一覧、望む状態、組み立て、Cloudflare Pages へ出すこと、ファビコン
- 観測：組み立てと出す 1 回のスパン（CI/CD の規約）は Reading Room からも出す。名前は [design/delivery.md](../design/delivery.md) の一覧のまま
- 設計は [design/delivery.md](../design/delivery.md) の「Reading Room を別のリポジトリにする」

## 出典

- [#410](https://github.com/hrt-0522/textbook-creator/issues/410)
- 2026-12-12 本人の言葉（スレッド「Reading Room を別のリポジトリに分ける」）
- [OpenGitOps の原則](https://opengitops.dev/)（望む状態を宣言し、バージョンを付けて置き、仕組みが引いて合わせる）
- [GitHub：リポジトリの名前を変えたときの転送](https://docs.github.com/en/repositories/creating-and-managing-repositories/renaming-a-repository)
- [GitHub Release の添付ファイルの大きさの上限](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases#storage-and-bandwidth-quotas)
