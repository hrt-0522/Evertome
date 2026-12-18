# 制約

この文書は、Evertome を作るときに選べないこと（規約・お金・動く環境・外のサービス・決まり）を 1 枚にまとめる。arc42 の 2 節にあたる。今を表す文書なので、制約が変わったら一緒に直す。なぜそうなったかは、各行の出典の ADR にある。

制約は、設計で選んだこととは違う。「ほかの案を選べない、選ぶと大きな代わりを払う」ものだけを書く。設計で選んだことは [design/](../design/overview.md) と [architecture/](../architecture/layers.md) にある。

## 1. 規約とお金

| 番号 | 制約 | 守り方 | 出典 |
| --- | --- | --- | --- |
| C-01 | 本番の本は、本人の Claude のサブスクリプションの利用枠で動かす。API キー（使った分だけ払う）は使わない | エージェントには `claude setup-token` の長期トークンだけを渡し、`ANTHROPIC_API_KEY` は空にする（adapters/claude/login.py） | [ADR 0009](../adr/0009-personal-use-subscription.md)・[0031](../adr/0031-separate-app-login.md) |
| C-02 | Anthropic の規約では、Agent SDK を使う道具に他人のサブスクリプションのログインを入れさせたり、預かったりしてはいけない。だから道具は配らない。配るなら各自の API キーが前提になる | ログインは本人のものを、アプリ専用の設定フォルダ（`CLAUDE_CONFIG_DIR`）に置くだけ | [ADR 0031](../adr/0031-separate-app-login.md)、[Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) |
| C-03 | 学ぶための実験は、本番の本と分け、実験用の本だけで行う。資格は本番と同じサブスクリプションの長期トークンで、API キーは使わない。動かせるのは Claude Code と Agent SDK を通す実験と、検査・レビューの役と採点役を Codex（本人の ChatGPT Pro のサブスクリプション、ChatGPT のログイン）で動かすことだけ | 実験用の本の作り方は、実験の段に入るときに決める。自前のハーネスで API を直接呼ぶ実験・書く役を他社のモデルにする段・他の人に使わせる段では資格を決め直す | [ADR 0040](../adr/0040-separate-experiments-with-api-key.md)、[ADR 0095](../adr/0095-experiments-on-subscription-token.md)、[ADR 0107](../adr/0107-codex-for-reviewers-and-grader.md)、[ロードマップ](roadmap/2026-12-17.md) 2・4 節 |
| C-04 | 利用枠には上限（週の上限を含む）がある。かかる日数は利用枠で決まるので、約束しない | 上限では戻る時刻まで待って続きから動く。モデルを下げない | [ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)・[0015](../adr/0015-never-stop-the-loop.md)、[never-stop.md](../design/never-stop.md) |
| C-05 | 本の品質と正しさを、時間とお金より先にする。モデルを自動で下げない。手順を省かない | 役ごとのモデルはバージョンを固定した名前で書く | [ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)・[0016](../adr/0016-model-per-role.md)、[models.md](../design/models.md) |
| C-06 | クラウドに移したあとの費用は、EC2 で月 1 万円ほどを目安にする。GPU はクラウドで使うときだけ立てて消す | 超えそうな置き方になるときは、先に本人に知らせる | [ロードマップ](roadmap/2026-12-08.md) 6.1 節 |
| C-07 | 出典は、主張を支えるものだけを引用する。実際の試験問題を写さない（資格対策本の構想） | 出典の検査役と関門。試験の守秘は要件定義と執筆の指示に書く（まだ作っていない） | [phases/execution.md](../design/phases/execution.md) |

## 2. 動く環境

| 番号 | 制約 | 今の形 | 出典 |
| --- | --- | --- | --- |
| C-10 | 今は本人の Mac 1 台で動かす | 画面のサーバーは launchd で常駐し、ループは子プロセス。ループが動くあいだは caffeinate で眠らせない。通知は macOS の通知センター（osascript）。コードの検証は macOS のサンドボックス（Seatbelt） | [ADR 0017](../adr/0017-ui-driven-resident-server.md)・[0026](../adr/0026-code-verifier-in-sandbox.md) |
| C-11 | Mac だけの部品（launchd・caffeinate・通知センター・Seatbelt）は、Mac と Linux の両方で動く形に替えていく。EC2（Linux）に移すため | 通知はファイル（runs/notifications.jsonl）に必ず残し、Mac のときだけ通知センターにも出す。ほかの部品はまだ Mac だけ | [ADR 0032](../adr/0032-roadmap-split-services.md)、[ロードマップ](roadmap/2026-12-08.md) 6.1 節 |
| C-12 | Python 3.12 以上と uv。エージェントは Claude Agent SDK（Python）で動かす | pyproject.toml の `requires-python` | [ADR 0007](../adr/0007-move-to-agent-sdk.md)、[README](../../README.md) |
| C-13 | 本のサイトは Tailwind の単体の CLI（v3.4.17 に固定）とヘッドレスの Chromium（Playwright）で書き出す。どちらも初めて使うときに自動で入れる | adapters/rendering/browser.py の `TAILWIND_VERSION` | [ADR 0020](../adr/0020-book-site-html-tailwind.md) |
| C-14 | 画面は React・TypeScript・Vite でビルドする。ビルドしたものは git に入れず、CI が Release `web-builds` に添付し、サーバーが起動するときに受け取る。Node.js は画面を作り直すときだけ要る | src/evertome/entrypoints/web_build.py・scripts/publish_web_build.py | [ADR 0090](../adr/0090-web-build-out-of-git.md) |
| C-15 | 画面のサーバーは、既定で 127.0.0.1 だけで待ち受ける。外から開くのは Tailscale を通す | entrypoints/api/security.py（Host と Origin を確かめる） | [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md)、[design/api.md](../design/api.md) 5 節 |
| C-16 | アプリのログインのトークンは、Mac ではキーチェーンに置かない（常駐から読むと許可のダイアログでループが止まる）。EC2 では AWS Systems Manager Parameter Store の SecureString に置く | Mac ではアプリ専用フォルダの login.json（0600） | [ADR 0031](../adr/0031-separate-app-login.md)、[ロードマップ](roadmap/2026-12-08.md) 6.1 節 |

## 3. 外のサービス

| 番号 | サービス | 何に使うか | 縛られること | 出典 |
| --- | --- | --- | --- | --- |
| C-20 | Anthropic（Claude） | すべてのエージェント | 1 節の規約と利用枠。モデルの名前と SDK の変更に合わせる | [ADR 0007](../adr/0007-move-to-agent-sdk.md)・[0009](../adr/0009-personal-use-subscription.md) |
| C-21 | GitHub | 道具のリポジトリ・Issue・CI・自動マージ。本ごとの控え。公開用のリポジトリ | 個人の非公開リポジトリなので、マージキューが使えない（自動マージは GitHub Actions で作った）。ブランチの保護は GitHub Pro にして使う（main のルールセット。[operations/github.md](../operations/github.md)）。自動マージの GITHUB_TOKEN では .github/workflows を書き換えられない。クラウドの Claude からはリポジトリを作れないので、控えのリポジトリは Mac の gh で作る | [ADR 0027](../adr/0027-automerge-with-actions.md)・[0030](../adr/0030-per-book-git-history.md)、[contributing.md](../development/contributing.md) 0 節 |
| C-22 | Cloudflare Pages | 本のサイトを出す | 公開用の GitHub リポジトリを Pages が見る形。Cloudflare の鍵は手元に置かない | [ADR 0028](../adr/0028-publish-on-cloudflare-pages.md) |
| C-23 | Web の検索と取得 | 要件定義の調査、出典の確認 | 出典は更新され続ける公式の資料。写しを持たず、その場で検索と取得をする。指定資料群の検索は [ADR 0113](../adr/0113-book-sources.md) に従う | [ADR 0013](../adr/0013-decision-ledger.md)・[0035](../adr/0035-record-visited-links.md) |
| C-24 | パッケージの置き場（PyPI・npm） | コードの検証役が使う | 検証役の通信は、パッケージの置き場と、本ごとに許したデータの置き場だけ。有料の API とクラウドにはつながない | [ADR 0026](../adr/0026-code-verifier-in-sandbox.md) |
| C-25 | Tailscale | 外から画面を開く | まだつないでいない | [ロードマップ](roadmap/2026-12-08.md) 6.1 節 |

## 4. 人と決まり

| 番号 | 制約 | 出典 |
| --- | --- | --- |
| C-30 | 作るのも使うのも本人 1 人。人に返すのは、本当に判断が要るものだけ（ループは止めない） | [ADR 0001](../adr/0001-human-on-the-loop.md)・[0025](../adr/0025-return-only-what-needs-a-human.md) |
| C-31 | 本を作る操作は、すべて画面（と同じ API を通る入口）から行う。ターミナルは道具を更新したときだけ | [ADR 0017](../adr/0017-ui-driven-resident-server.md)・[0034](../adr/0034-one-typed-api-for-all-entrypoints.md) |
| C-32 | 決めたことを変えるときは、先に本人に確かめ、ADR を足す | [adr/README.md](../adr/README.md) |
| C-33 | コードの変更は 1 Issue 1 PR 1 コミット。CI が通れば自動でマージする | [ADR 0023](../adr/0023-issue-pr-flow-conventional-commits.md)・[0027](../adr/0027-automerge-with-actions.md)、[contributing.md](../development/contributing.md) |
| C-34 | 文書・画面・コミットの要約は日本語。専門用語と英語の略語に頼らない | [contributing.md](../development/contributing.md) 1 節、本人の進め方の決まり |
| C-35 | このアプリで作った本は `books/` に置き、道具の git には入れない（本ごとの git で記録する）。市販の本の置き場（~/Private/Tech/Book）と、別に作った「AIエージェントシステムの教科書」の元のフォルダは使わない・触らない | [ADR 0030](../adr/0030-per-book-git-history.md)、[README](../../README.md) のフォルダの構成 |
| C-36 | 設計は、1 人・1 台で足りるかではなく、大きな規模を前提に評価する（この道具は設計を学ぶ場でもある） | [ADR 0032](../adr/0032-roadmap-split-services.md) |

## 5. 決めていないこと

| こと | 推奨 |
| --- | --- |
| 実験で API キーを使うか | 今は使わない（C-03、[ADR 0095](../adr/0095-experiments-on-subscription-token.md)）。自前のハーネスで API を直接呼ぶ実験・書く役を他社のモデルにするときに決め直し、使うならキーごとの月の上限も一緒に決める（[ロードマップ 2026-12-17](roadmap/2026-12-17.md) 2 節）。Codex の検査役・採点役もサブスクリプションで動かす（[ADR 0107](../adr/0107-codex-for-reviewers-and-grader.md)） |
| Mac だけの部品（launchd・caffeinate・Seatbelt）を何に替えるか | EC2 へ移す段で、systemd・眠らせない設定が要らない常時起動の機械・Linux のサンドボックス（bubblewrap）を候補にする |
