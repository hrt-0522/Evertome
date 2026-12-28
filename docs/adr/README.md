# 決めたことの記録（ADR）

道具が今の形になるまでに決めた、設計の大事なことを 1 件 1 ファイルで残す。変わってきた流れを時間の順に読むときは [history.md](../history.md) を見る。

## 書き方

- ファイル名は `<4 桁の番号>-<英語の短い名前>.md`。番号は決めた順に振り、あとから振り直さない。番号は `python3 scripts/next_adr_number.py` で決める（開いている PR が使った番号を避ける）。重なると CI（tests/docs/test_adr_numbers.py）が落ちる
- 見出しは「状況・決定・理由・ほかの案・結果・出典」。
- 状態は「採用」か「置き換えられた」。後の決定が前の決定を置き換えたときは、両方の「状態」に相手へのリンクを張る。前のファイルは消さない。
- 出典には、コミット・PR・Issue・文書・チャットを書く。記録に理由や日付がなく、筋から考えたものは「推測」と書く。
- 「元のプロジェクトのチャット」は、このリポジトリを作る前（2026-11-04〜11-09）の claude.ai のチャット。時刻は日本時間。
- 新しく大事なことを決めたら、同じ PR で次の番号の ADR を足し、この一覧にも足す。

## 一覧

| 番号 | 日付 | 決めたこと | 状態 |
| --- | --- | --- | --- |
| [0001](0001-human-on-the-loop.md) | 2026-11-04 | 作業をループにして、人をループの外に出す（Human on the loop） | 採用 |
| [0002](0002-shell-loop-with-claude-p.md) | 2026-11-04 | 外側のループはシェルから `claude -p` を呼び、合否と状態はコードが持つ | 置き換えられた → [0007](0007-move-to-agent-sdk.md) |
| [0003](0003-quality-first-no-model-downgrade.md) | 2026-11-04 | 品質が第一：モデルを下げず、手順を省かず、利用枠は待つ | 採用 |
| [0004](0004-errors-vs-improvements.md) | 2026-11-04 | 指摘を「誤り」と「改善」に分け、誤りだけで差し戻す | 採用 |
| [0005](0005-separate-writer-and-reviewer-processes.md) | 2026-11-04 | 書き手と検査役を別のプロセスに分け、サブエージェントは使わない | 採用 |
| [0006](0006-rereview-errors-and-diff-only.md) | 2026-11-05 | 2 周目の検査は「前の周の誤り＋差分」だけを見る | 採用 |
| [0007](0007-move-to-agent-sdk.md) | 2026-11-07 | Python の Agent SDK に移る | 採用 |
| [0008](0008-graph-engine-with-otel.md) | 2026-11-08 | 流れをグラフのデータで持ち、OTel の形で記録して画面に出す（graphloop） | 採用 |
| [0009](0009-personal-use-subscription.md) | 2026-11-08 | 自分用として、サブスクリプションで動かす | 採用 |
| [0010](0010-fresh-session-file-handoff.md) | 2026-11-08 | 役は毎回新しいセッションで始め、引き継ぎはファイルで行う | 採用 |
| [0011](0011-phases-and-design-document.md) | 2026-11-08 | 要件定義・計画・実行・仕上げのフェーズに分け、計画と実行を設計書でつなぐ | 採用 |
| [0012](0012-human-check-in-finish.md) | 2026-11-08 | 仕上げで、章と章の食い違いを人が確かめる | 置き換えられた → [0024](0024-finish-does-not-return-to-human.md) |
| [0013](0013-decision-ledger.md) | 2026-11-08 | 決めごと台帳を作り、ぶれてはいけないことだけを必ず見せる（RAG は使わない） | 採用 |
| [0014](0014-deterministic-in-code.md) | 2026-11-08 | 決まった処理はプログラム、推論が要る処理だけエージェント | 採用 |
| [0015](0015-never-stop-the-loop.md) | 2026-11-08 | ループは止めない：利用枠は待ち、落ちたら起こし直し、だめな章は脇に置く | 採用 |
| [0016](0016-model-per-role.md) | 2026-11-08 | 役ごとにモデルを選ぶ | 採用 |
| [0017](0017-ui-driven-resident-server.md) | 2026-11-08 | 本を作る操作はすべて画面から：常駐のサーバーがループを持つ | 採用 |
| [0018](0018-one-repo-three-layers.md) | 2026-11-08 | graphloop と本の作り方を 1 つのリポジトリにまとめ、層は engine ← book ← server | 採用 |
| [0019](0019-rename-and-domain-settings.md) | 2026-11-09 | 名前を Textbook Creator にし、分野の違いは「分野の設定」に分ける | 採用（名前は置き換えられた → [0075](0075-rename-to-evertome.md)） |
| [0020](0020-book-site-html-tailwind.md) | 2026-11-09 | 本のサイトは Astro をやめて HTML ＋ Tailwind で作る | 採用 |
| [0021](0021-chat-agent-only-proposes.md) | 2026-11-09 | チャットのエージェントは案を出すだけで、原稿は直さない | 採用 |
| [0022](0022-clean-architecture-import-linter.md) | 2026-11-11 | ポートとアダプターの形に移し、層の向きを import-linter で CI が検査する | 採用 |
| [0023](0023-issue-pr-flow-conventional-commits.md) | 2026-11-12 | 直すときは Issue → ブランチ → PR、コミットは Conventional Commits | 採用 |
| [0024](0024-finish-does-not-return-to-human.md) | 2026-11-18 | 仕上げを人に返さず、計画から修正まで止めずに続ける | 採用 |
| [0025](0025-return-only-what-needs-a-human.md) | 2026-11-18 | 人に返すのは、人の手が本当に要るものだけにする | 採用 |
| [0026](0026-code-verifier-in-sandbox.md) | 2026-11-21 | コード例はサンドボックスで動かして確かめる（コードの検証役） | 採用 |
| [0027](0027-automerge-with-actions.md) | 2026-11-22 | CI が通った PR は、GitHub Actions で自動でマージする | 採用 |
| [0028](0028-publish-on-cloudflare-pages.md) | 2026-11-23 | 本のサイトは、公開用リポジトリを通して Cloudflare Pages で出す | 採用（出し方は改めた → [0066](0066-split-reading-room-repository.md)・[0106](0106-publish-through-github-api-to-pages.md)） |
| [0029](0029-upload-requirement-resources.md) | 2026-11-25 | 要件定義の資料は画面から置き、読める形にするのはプログラム | 採用 |
| [0030](0030-per-book-git-history.md) | 2026-11-27 | 本ごとに git でバージョンを記録し、非公開リポジトリに控えを送る | 採用 |
| [0031](0031-separate-app-login.md) | 2026-12-05 | アプリのログインをターミナルの claude と分ける（API キーは使わない） | 採用 |
| [0032](0032-roadmap-split-services.md) | 2026-12-08 | 長期の計画：生成・観測・評価を、EC2 へ移す前に別のサービスとして切り出す | 採用 |
| [0033](0033-bundle-manual-separate-from-dev-docs.md) | 2026-12-08 | 使い方はアプリに同梱し、アプリのエージェントに開発用の文書を読ませない | 採用 |
| [0034](0034-one-typed-api-for-all-entrypoints.md) | 2026-12-09 | 入口を 5 つにし、すべて 1 つの型付きの API を通す。抜けは CI で止める | 採用（入口の範囲は [0108](0108-web-and-mcp.md) で変更） |
| [0035](0035-record-visited-links.md) | 2026-12-09 | 見に行ったリンクを生ログからプログラムで集めて残す | 採用 |
| [0036](0036-knowledge-contract-inside-generation.md) | 2026-12-09 | 知識は 4 つめの基盤にせず、読み書きの口だけ決めて生成の中に置く | 採用 |
| [0037](0037-otlp-and-contracts-first.md) | 2026-12-10 | 観測は OTLP で Collector に集め、基盤どうしの約束を先に型で固める | 採用 |
| [0038](0038-split-gate-and-external-grading.md) | 2026-12-09 | 評価を「ループの中の関門」と「外からの採点」に分ける | 採用 |
| [0039](0039-english-book-id-separate-from-title.md) | 2026-12-09 | 本のフォルダ名（ID）を英語の識別子にし、題と分ける | 採用 |
| [0040](0040-separate-experiments-with-api-key.md) | 2026-12-10 | 本番と実験を分け、実験は API キーで動かす | 採用（API キーは置き換えられた → [0095](0095-experiments-on-subscription-token.md)） |
| [0041](0041-serial-automerge-queue.md) | 2026-12-10 | 自動マージは並べずに、1 本ずつ順番に進める | 採用 |
| [0042](0042-semver-tags-and-github-releases.md) | 2026-12-10 | 道具のバージョンはコミットの type から自動で決めてタグにし、変更の記録は GitHub の Release にする | 採用 |
| [0043](0043-mit-license.md) | 2026-12-10 | 道具のライセンスを MIT にする | 採用 |
| [0044](0044-sso-with-external-identity-provider.md) | 2026-12-10 | ログインは外の ID 提供元に任せる（SSO・OAuth 2.1） | 採用 |
| [0045](0045-auth0-configured-with-terraform.md) | 2026-12-11 | ID 提供元は Auth0 にし、設定は Terraform で持つ | 採用 |
| [0046](0046-keep-own-workflow-engine.md) | 2026-12-11 | エンジン（graphloop）は既製のフレームワークを使わず、自作のまま持つ | 採用 |
| [0047](0047-split-delivery-platform.md) | 2026-12-11 | 公開の流れを、生成から切り離した 4 つめの基盤「配布（delivery）」にする | 採用 |
| [0048](0048-two-level-navigation-and-path-urls.md) | 2026-12-12 | 画面の案内を「全体」と「本の中」の 2 段にし、URL をふつうのパスにする | 採用 |
| [0049](0049-standard-web-foundation-libraries.md) | 2026-12-12 | 画面の土台（場所・データの取得・部品）は定番の既製のものに任せる | 採用 |
| [0050](0050-query-cache-invalidated-by-events.md) | 2026-12-12 | 画面の控えは変化の知らせで読み直し、時間では古くしない | 採用 |
| [0051](0051-design-tokens-and-shadcn-kit.md) | 2026-12-12 | 見た目の決まりは shadcn/ui の名前で 1 か所に持ち、基本の部品は Base UI 版を手元に置く | 採用 |
| [0052](0052-narrow-screen-drawer-and-contrast.md) | 2026-12-12 | 狭い画面では案内を引き出しにたたみ、文字の見え方の比は 4.5 以上にする | 採用 |
| [0053](0053-data-table-on-tanstack-table.md) | 2026-12-12 | 一覧の表は TanStack Table の上に 1 つの部品（DataTable）として作り、行は押させず名前をリンクにする | 採用 |
| [0054](0054-split-book-settings-releases-and-global-settings.md) | 2026-12-12 | 本の設定・公開・全体の設定を別のページに分け、設定はそれぞれ 1 か所でだけ変える | 採用（公開のページの中身は置き換えられた → [0105](0105-releases-only-publishes-in-two-target-cards.md)） |
| [0055](0055-book-overview-hub-loop-diagram.md) | 2026-12-12 | 本の概要は「あなたの番」とループの図を置くハブにし、図は HTML の一覧で描く | 採用（図を主役に置く部分は置き換えられた → [0101](0101-book-overview-console.md)） |
| [0056](0056-chapters-api-and-pages.md) | 2026-12-12 | 章を資源にし、章の一覧と章 1 つのページを足す | 採用 |
| [0057](0057-trace-per-unit-of-work.md) | 2026-12-12 | トレースは仕事の単位（章の 1 試行・修正項目の 1 試行）で切り、実行とリンクでつなぐ | 採用 |
| [0058](0058-book-traces-by-unit-of-work.md) | 2026-12-12 | 本 1 冊のトレースは、仕事の単位の一覧から開き、試行の木に周ごとの判定を並べる | 採用 |
| [0059](0059-status-board-and-your-turn-on-the-server.md) | 2026-12-12 | 状態の画面を足し、「あなたの番」の決め方をサーバーの 1 か所に移す | 採用 |
| [0060](0060-traces-across-books.md) | 2026-12-12 | トレースを本をまたいで並べ、本ごとの読み手の索引を使い回す | 採用 |
| [0061](0061-trace-chat-and-intake-turns.md) | 2026-12-12 | チャット欄と要件定義の 1 回のやり取りを、仕事の記録の隣に 1 トレースずつ書く | 採用 |
| [0062](0062-backup-and-publish-on-the-status-board.md) | 2026-12-12 | 状態の画面に、本ごとの控えと公開の状態を並べる | 採用 |
| [0063](0063-change-log-by-record-with-paragraph-diff.md) | 2026-12-12 | 本の変更の記録を、記録ごとに章の本文のまとまりで比べて見せる | 採用 |
| [0064](0064-long-work-as-jobs.md) | 2026-12-12 | 残りの長い処理を仕事（202）にそろえ、結果の一言を仕事に残す | 採用 |
| [0065](0065-english-place-names-japanese-content.md) | 2026-12-12 | 画面の場所の名前は IT で定番の英語にし、中身は日本語のままにする | 採用 |
| [0066](0066-split-reading-room-repository.md) | 2026-12-12 | Reading Room を別のリポジトリにし、本はリリースで受け取って組み立てる | 採用 |
| [0067](0067-protect-main-with-ruleset.md) | 2026-12-12 | GitHub を Pro にし、main をルールセットで守る。必須の検査は CI が出す 1 つの印にする | 採用 |
| [0068](0068-app-favicon-book-and-loop.md) | 2026-12-12 | 画面のファビコンを「開いた本とループ」にし、SVG から作る | 採用 |
| [0069](0069-floating-chat-button.md) | 2026-12-12 | チャット欄の入口を、画面の右下に浮かぶボタン 1 つにする | 採用 |
| [0070](0070-pr-title-is-the-commit.md) | 2026-12-12 | main のコミットは PR ごとに 1 つ（squash）とし、決まりの中心を PR の題に移す | 採用 |
| [0071](0071-ci-minutes-fewer-jobs-shorter-waits.md) | 2026-12-12 | CI の分を、検査を減らさずにジョブの数と待ち時間で減らす | 採用 |
| [0072](0072-adr-numbers-checked-in-ci.md) | 2026-12-12 | ADR の番号は、開いている PR も見る道具で決め、重なりは CI で落とす | 採用 |
| [0073](0073-automerge-skips-fork-pull-requests.md) | 2026-12-12 | 自動マージの列は、フォークから来た PR を進めない | 採用 |
| [0074](0074-react-i18next-with-typed-dictionaries.md) | 2026-12-12 | 画面の多言語化は react-i18next で、型で形をそろえた言語ごとの辞書から引く | 採用 |
| [0075](0075-rename-to-evertome.md) | 2026-12-12 | 道具の名前を Evertome にする（長い文書を作る道具。識別子は小文字の evertome） | 採用 |
| [0076](0076-require-test-tools-in-ci.md) | 2026-12-12 | 道具が要るテストは印で示し、CI では飛ばさずに落とす | 採用 |
| [0077](0077-cn-package-for-class-merging.md) | 2026-12-12 | クラスをつなぐ関数 cn の中身を、clsx＋tailwind-merge から npm の cn に替える | 採用 |
| [0078](0078-server-words-by-id-translated-on-screen.md) | 2026-12-12 | サーバーが返す決まった言葉は、ID を画面の辞書で訳す | 採用 |
| [0079](0079-run-jobs-in-a-worker-process.md) | 2026-12-12 | 仕事を API の外のワーカーのプロセスで動かし、ファイルの列でつなぐ | 採用 |
| [0080](0080-shadcn-parts-via-cli.md) | 2026-12-12 | shadcn/ui の基本の部品は、CLI で入れたままの形で持ち、上流との差を CLI で見る | 採用 |
| [0081](0081-sentences-built-by-their-owner-in-each-language.md) | 2026-12-12 | サーバーが文として作るものは、文の持ち主が言語ごとの言い方を持つ | 採用 |
| [0082](0082-recorded-sentences-keep-codes.md) | 2026-12-12 | 記録に文で残すものは、code と値も一緒に残す | 採用 |
| [0083](0083-node-notes-keep-codes.md) | 2026-12-12 | ノードの結果のメモと章のメモも、言い方の code と値で残す | 採用 |
| [0084](0084-new-book-event-rereads-whole-book.md) | 2026-12-12 | 初めて見えた本の知らせでは、その本の控えを全部と、待っている仕事を読み直す | 採用 |
| [0085](0085-bruno-collection-generated-from-openapi.md) | 2026-12-12 | 手で試す要求の集まりは Bruno で、操作ごとの要求は openapi.json から作ってリポジトリに置く | 採用 |
| [0086](0086-auth0-identifiers-renamed.md) | 2026-12-13 | Auth0 の API の識別子と Google の接続名も Evertome にそろえる | 採用 |
| [0087](0087-manual-as-multi-page-user-guide.md) | 2026-12-13 | 同梱の使い方を複数のページの製品の手引きにし、画面と照らす検査を CI に置く | 採用 |
| [0088](0088-manual-photos-taken-by-script.md) | 2026-12-13 | 使い方に写真を入れ、写真はチュートリアルを画面で通すスクリプトで撮る | 採用 |
| [0089](0089-user-guide-rendered-in-the-app.md) | 2026-12-13 | 使い方の HTML は画面が Markdown から描き、左のメニューの「User guide」で開く | 採用 |
| [0090](0090-web-build-out-of-git.md) | 2026-12-14 | ビルドした画面は git に入れず、CI がビルドして Release から配る | 採用 |
| [0091](0091-platforms-first-layers-inside.md) | 2026-12-14 | フォルダは基盤を第一の分け方にし、どの基盤の中も同じ 3 層にそろえる | 採用 |
| [0092](0092-duckdb-reads-records-in-place.md) | 2026-12-14 | DuckDB は記録のファイルをその場で読む問い合わせの道具にし、置き場にはしない | 採用 |
| [0093](0093-clients-folder.md) | 2026-12-14 | クライアントは同じリポジトリの clients/ の下に置き、サーバーとの境目を検査で縛る | 採用 |
| [0094](0094-light-beige-theme-semantic-colors-only.md) | 2026-12-14 | 画面の地を明るいベージュにし、色は意味の名前でだけ書く | 採用 |
| [0095](0095-experiments-on-subscription-token.md) | 2026-12-14 | 実験も API キーを使わず、サブスクリプションの長期トークンで動かす | 採用（他社のモデルの資格は決めた → [0107](0107-codex-for-reviewers-and-grader.md)） |
| [0096](0096-per-book-model-lineups-for-experiments.md) | 2026-12-14 | モデルの組み合わせを本ごとに持たせ、替えられるのは実験の本だけにする | 採用（検査役・採点役を替えないは改めた → [0107](0107-codex-for-reviewers-and-grader.md)） |
| [0097](0097-config-version-fingerprint.md) | 2026-12-14 | 設定のバージョンは、今のコードと本の設定から作る指紋にし、実行の頭のスパンと関門の記録に付ける | 採用 |
| [0098](0098-problem-sets-for-model-comparison.md) | 2026-12-14 | モデルを比べる題材は同梱の問題のセットにし、指紋で書き換えを止める | 採用 |
| [0099](0099-daily-usage-before-collector.md) | 2026-12-14 | 本をまたいだ費用の問い合わせは、Collector を待たずに今の記録で作り、読む元を口で差し替える | 採用 |
| [0100](0100-console-home.md) | 2026-12-14 | 画面を開いたときのページを Console Home にし、全部の本と 4 つの基盤の今を 1 枚で見せる | 採用（費用の数え方は置き換えられた → [0104](0104-costs-from-daily-usage.md)） |
| [0101](0101-book-overview-console.md) | 2026-12-14 | 本の概要を、フェーズの帯・数字の欄・章の様子と配布の欄に組み直し、ループの図はたたむ | 採用 |
| [0102](0102-platform-summaries.md) | 2026-12-14 | 基盤のトップに、本をまたいだ数字と要約の欄を置く（今ある API を画面でまとめる） | 採用 |
| [0103](0103-console-shell-by-platform.md) | 2026-12-14 | 画面の外枠をコンソールの形にし、案内を 4 つの基盤で分ける | 採用 |
| [0104](0104-costs-from-daily-usage.md) | 2026-12-14 | 画面の費用は、本と日ごとの費用の API（GET /usage/daily）から数える | 採用 |
| [0105](0105-releases-only-publishes-in-two-target-cards.md) | 2026-12-15 | Releases は外に出すことだけにし、テスト公開と公開（本番）を 2 枚のカードに分ける | 採用 |
| [0106](0106-publish-through-github-api-to-pages.md) | 2026-12-15 | 公開は GitHub の API だけで行い、Cloudflare Pages が reading-room を直接組み立てる | 採用 |
| [0107](0107-codex-for-reviewers-and-grader.md) | 2026-12-17 | 検査・レビューの役と採点役を Codex（ChatGPT Pro のサブスクリプション）で動かし、書く役は Claude のままにする | 採用 |
| [0108](0108-web-and-mcp.md) | 2026-12-17 | 利用者の入口は Web ブラウザに絞り、運用 CLI を残し、エージェントとは MCP でつなぐ | 採用（0034 の入口の範囲を変更） |
| [0109](0109-experiment-models.md) | 2026-12-18 | 実験本で役ごとのモデル指定と確定結果を分ける | 提案 |
| [0110](0110-material-selection.md) | 2026-12-18 | 説明ごとの学習目標で教材を選ぶ | 採用 |
| [0111](0111-static-templates.md) | 2026-12-18 | 教材を章の組み立て時に静的ファイルへ展開する | 採用 |
| [0112](0112-python-integer-worker.md) | 2026-12-18 | 読者の整数計算を専用 Worker で解釈する | 採用 |
| [0113](0113-book-sources.md) | 2026-12-18 | 本が指定した原文だけを取得し、照合する | 採用 |
| [0114](0114-interactive-learning-workspace.md) | 2026-12-18 | 製品のテーマを「触って試せる学習の場」へ広げ、教材はデータ、動きは共通のランタイムにする | 採用 |
| [0115](0115-official-provider-sdks.md) | 2026-12-21 | Codex と Claude の通信は公式 SDK に任せる | 採用 |
| [0116](0116-listing-runtime.md) | 2026-12-23 | 掲載コードを独立した Worker で検査・実行する | 提案 |
| [0117](0117-stage.md) | 2026-12-28 | 動く図は、制限した手順を組み立てのときに動かして作る 1 つの部品にする | 採用 |
| [0118](0118-motion-judgement.md) | 2026-12-28 | 動かして見せるかは、読者が頭の中で追う変化から説明ごとに決め、レビューが 1 件ずつ判定する | 採用 |
| [0119](0119-lab-structures.md) | 2026-12-28 | 掲載コードで、クラスと標準のデータ構造を使えるようにする | 採用（0116 の Python の範囲を変更） |
| [0120](0120-repair-rejected-plan.md) | 2026-12-28 | 形の検査で落ちた計画は、前回の出力を返して指摘の所だけ直させる | 採用 |
| [0121](0121-continue-failed-plan.md) | 2026-12-28 | 確定前に失敗で終わった計画は、できた部を残して続きから始める | 採用 |
| [0122](0122-scoped-unmet.md) | 2026-12-28 | 実現できない約束は一度見直して記録し、受け持つ章の執筆だけを止める | 採用 |
| [0123](0123-book-pages-in-screen.md) | 2026-12-28 | 画面の中の本のページは同じ送り元で動かし、できることを CSP で絞る | 採用 |
| [0124](0124-stage-legibility.md) | 2026-12-28 | 動く図の軸は値ごとにも合わせられるようにし、読めない図と答えの先見せを設計の検査で返す | 採用 |
| [0125](0125-false-holds.md) | 2026-12-28 | 検査の限界は記録にとどめ、前の組立の指摘は確かめ直し、道具が変われば止めた章を検査し直す | 採用 |
| [0126](0126-write-appendices.md) | 2026-12-28 | 計画した付録は、章のあと・表紙の前に、章と同じ手順で書く | 採用 |
| [0127](0127-steady-reviews.md) | 2026-12-28 | 「誤り」は起きることで決め、前の試行の判定を検査役に渡す | 採用 |
| [0128](0128-replan-conventions.md) | 2026-12-29 | 再計画では、指摘が名指しした本全体の決まりの行だけを直せる | 採用 |
| [0129](0129-ledger-follows-design.md) | 2026-12-29 | 計画をやり直したら台帳を合わせ、止めた原因が直った章は検査し直す | 採用 |
| [0130](0130-ledger-only-real-drift.md) | 2026-12-29 | 仕上げが足す書き方の決まりは、いま原稿でぶれているものだけにし、表記だけでは章を落とさない | 採用 |
| [0131](0131-listings-on-required-versions.md) | 2026-12-29 | 掲載コードを、要件書にある Python のバージョンでも道具が動かし、記録を検査役に渡す | 採用 |
