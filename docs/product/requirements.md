# 機能の要件

この文書は、Evertome ができることの全部を表す正本。今を表す文書なので、できることが変わったらコードと同じ PR で直す。なぜそう決めたかは [adr/](../adr/README.md) にある。

- 何を作り、何をやらないか：[vision.md](vision.md)
- 誰が使うか：[stakeholders.md](stakeholders.md)
- 品質の要件（止めない・守り・正しさ・見える化・保守性）：まだ：#180
- 選べないこと：[constraints.md](constraints.md)
- まだ作っていない構想（資格対策本・ワークスペース・分野の設定）：[roadmap/2026-11-20.md](roadmap/2026-11-20.md)

## 読み方

- **番号**：`FR-<区分>-<番号>`。区分は 3 節の見出しの英字。番号は消さず、やめた要件は「やめた」と書いて残す
- **状態**：済（コードにある）・一部（足りないところを Issue に書く）・未（Issue の番号）
- **API**：その要件を満たす `/api/v1` の操作（operation_id。[design/api.md](../design/api.md)・[api/openapi.json](../../api/openapi.json)）。「ループ」はワーカーの中の動きで、API からは Start・Stop と読み取りでしか触れない。Web 画面と今後の MCP は同じ操作を呼ぶ（[ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md)）。4 節に、操作から要件を引く表がある

## 1. 範囲

### 1.1 やること

- 対話で要件書を作り、設計書（部・章・節・図・合格の条件）を計画し、章を書いて検査し、仕上げ、直し続ける
- 複数の本を扱う（books/ の下に 1 冊 1 フォルダ。フォルダ名は英語の ID）
- 本のサイトを HTML ＋ Tailwind で書き出し、Cloudflare Pages で公開する
- 本ごとの修正の履歴を git で残し、非公開のリポジトリに控えを送る
- 実行の記録（トレース・メトリクス・見に行ったリンク）を見られるようにする

### 1.2 やらないこと

| やらないこと | 理由 |
| --- | --- |
| 公式サイト全体の無指定の RAG | 材料は更新され続ける公式の資料なので、その場で検索と取得をする（[ADR 0013](../adr/0013-decision-ledger.md)） |
| 全体を指揮するエージェント | 次に誰が動くかはグラフが、合否はルールが決める（[ADR 0014](../adr/0014-deterministic-in-code.md)） |
| 利用枠が足りないときに下のモデルに落とす | 同じ本の品質がそろわなくなるので、待つ（[ADR 0003](../adr/0003-quality-first-no-model-downgrade.md)） |
| チャット欄のエージェントが原稿を直す | 直すのはループだけで、どの直しも関門を通す（[ADR 0021](../adr/0021-chat-agent-only-proposes.md)） |
| 仕上げのあとに実行と仕上げへ戻る・「完成」の区切り | 仕上げのあとは修正のフェーズで直し続ける（[ADR 0024](../adr/0024-finish-does-not-return-to-human.md)） |
| ほかの人と一緒に使う | 使うのは本人だけ（[ADR 0009](../adr/0009-personal-use-subscription.md)） |
| 辞書のように形の違う成果物、電子書籍。読むときにサーバーや LLM を使うこと | [vision.md](vision.md)・[ADR 0114](../adr/0114-interactive-learning-workspace.md)（動く教材は 2026-12-18 からやること） |

## 2. 本のライフサイクル

フェーズは 要件定義 → 計画 → 実行 → 仕上げ → 修正 の順に進む。要件書を確定したら、計画・実行・仕上げは止まらずに続けて動き、修正のフェーズに入る。修正に終わりはない。Start は 1 つで、本の状態から動くフェーズが決まる。

| フェーズ | エージェントがすること | 人がすること |
| --- | --- | --- |
| 要件定義 | 選択肢で聞き、要件書の下書きを作る | 答えて「作る」を押す |
| 計画 | 構成 → 部ごとの細分化 → 機械の検査 → 計画レビュー | 設計書を読む（読まなくても進む） |
| 実行 | 章ごとに 執筆 → 機械の検査 → 内容の検査 → 出典の検査（→ コードの検証）→ 関門 | 求められた素材を置く |
| 仕上げ | 部ごとの一貫性レビューと図のレビュー → 全体を照らすレビュー → 表記・用語・言い回し・図を直す | 何もしない（報告は読める） |
| 修正 | 修正項目を振り分け、採用したものを 1 件ずつ関門付きで直す | 要確認だけを見る。直したいことを足す |

フェーズごとの動きの設計は [design/phases/](../design/phases/requirements.md) にある。

## 3. 機能の要件

### 3.1 本（BK）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-BK-01 | 題と英語の名前（英小文字・数字・ハイフン）を入れて本を作る。英語の名前は本のフォルダ名（ID）と公開用の名前になり、ほかの本と重ならない。題と ID は分かれていて、ID は作ったあと変えない | 済 | `create_book` |
| FR-BK-02 | 作り物のセッションで試す本を作れる。利用枠を使わず、画面と流れだけを試す | 済 | `create_book` |
| FR-BK-03 | 本の一覧で、本ごとの動いているか・最後に更新した時刻を見る | 済（控えと公開の状態を出すのは 未：#101） | `list_books` |
| FR-BK-04 | 本のトップで、ループの様子・指示・最新の実行・最後の知らせ・フェーズごとの状態・人が置く素材を見る | 済 | `book_detail` |
| FR-BK-05 | 本の名前（画面に出す名前）を変える。ID と URL は変わらない | 済 | `update_book` |
| FR-BK-06 | 題から作った前のフォルダ名を、英語の ID に移す。前の URL でも開ける | 済 | `change_book_id` |
| FR-BK-07 | 本を消す。フォルダは books/.trash/ に移し、戻せるようにする。動いている本は移せない | 済 | `delete_book` |

### 3.2 要件定義（RQ）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-RQ-01 | 要件定義のエージェントが、一度に少しずつ、選択肢を示して聞く。選択肢にないことは書いて答えられる | 済 | `get_intake`・`answer` |
| FR-RQ-02 | テーマの今の状況（主な話題・公式の資料・バージョン）を、調査のサブエージェントがウェブ検索と取得で調べる | 済 | `answer` |
| FR-RQ-03 | 要件書の下書きを直接直せる。会話と下書きはファイルに残し、閉じても続きから | 済 | `edit_draft`・`get_intake` |
| FR-RQ-04 | 資料（試験ガイドの PDF など）を置ける。PDF はプログラムが文字に起こし、読めないものは「読めません」と出す。読めない資料があっても確定は止めない | 済 | `place_resource`・`remove_resource` |
| FR-RQ-05 | 前の本の確定した要件書に合わせられる。エージェントはほかの本の最新の要件書を読むだけで、項目ごとに使うか直すかを聞く | 済 | `answer`・`list_book_requirements` |
| FR-RQ-06 | 要件書の形（必須の項目・矛盾）の検査に通ったときだけ「作る」を押せる。押すとバージョンを確定し、計画を始める。確定したバージョンの一覧と中身を読める | 済 | `commit`・`list_requirements_versions`・`get_requirements_version` |
| FR-RQ-07 | 確定したあとも要件書を変えられる。設計書がある本では、見積もり役が影響を見積もり、人が「一部を直す」か「計画からやり直す」を選ぶ。選ぶまでは今のフェーズを続ける | 済 | `commit`・`assess_again`・`decide` |
| FR-RQ-08 | 「一部を直す」：足す章を見積もりの位置に差し込み、足す章と書き直す章だけ設計し直す。書き直す章と番号のずれた章は修正項目になる | 済 | `decide` |

### 3.3 計画（PL）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-PL-01 | 本全体の構成 → 部ごとの細分化、の順に分けて決める（全章を 1 回で決めない） | 済 | ループ |
| FR-PL-02 | 機械の検査と計画レビューの指摘で、構成から・部だけやり直す（機械検査の不合格と計画レビューを別々に最大 4 回）。直りきらなければ記録して確定する | 済 | ループ |
| FR-PL-03 | 構成の直しが部の中身に関係ないときは、部の細分化をやり直さない | 未：#130 | ループ |
| FR-PL-04 | 人が置く素材（公式アイコンなど）の入手先・手順・置く場所・使う章を設計書に書き、「あなたがやること」に出す | 済 | `book_detail` |
| FR-PL-05 | 確定した設計書・決めきれなかったこと・計画レビューを、人が読める形で出す。設計書を画面で直す操作はない（要件書を変える） | 済 | `documents` |
| FR-PL-06 | 説明ごとに目標と試し方を考え、必要な教材を選ぶ。整数コードの出力を学習率として試す場合だけ勾配降下と連携する。種類や個数の割り当てはしない | 済 | ループ |

### 3.4 実行（WR）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-WR-01 | 章ごとに 執筆 → 書き出しと機械の検査 → 内容の検査 → 出典の検査 → 関門。不合格なら指摘を返して書き直す | 済 | ループ |
| FR-WR-02 | 関門はプログラムが決める：機械の検査、2 つの検査役の判定（誤り 0 件、前の周の誤りが直った）、検査のあとに原稿が変わっていない | 済 | ループ |
| FR-WR-03 | 上限（1 試行 2 周 × 2 試行）まで不合格の章は要確認にして脇に置き、ほかの章を進める | 済 | ループ |
| FR-WR-04 | 素材が置かれていない章は書かずに後回し（素材待ち）。置かれたら見回りが新しい実行で書く | 済 | ループ |
| FR-WR-05 | 役の取り決め：執筆役は判定・進み具合・設計書を、検査役は原稿を書き換えられない。破ればその周は無効 | 済 | ループ |
| FR-WR-06 | 章の合格で、その章の決めごとを台帳に決定として入れる。決定と矛盾するものは入れずに残す | 済 | ループ |
| FR-WR-07 | 出典は主張を支える資料だけ。支える資料がなければ、出典を外して言い過ぎない形にする | 済 | ループ |
| FR-WR-08 | 本ごとに切り替えて、コードの検証役が章のコードをサンドボックスで動かして確かめる。通信はパッケージの置き場と、本ごとに許したデータの置き場だけ | 済 | `get_book_settings`・`update_book_settings` |
| FR-WR-09 | 全章のあとに表紙の本文（本書の構成と読み方・全体像の図・目次）を、章と同じ関門で書く | 済 | ループ |
| FR-WR-10 | 章の一覧（設計書の並び順。状態・試行の数・言葉で絞り込み、サーバーで区切って読む）と、章 1 つの詳細（今の様子・周ごとの検査役とコードの検証の判定・この章を直す修正項目）を見る（#359。章 1,000 を前提に、本の言葉で章を探して開く） | 済 | `list_chapters`・`get_chapter` |
| FR-WR-11 | [連携した教材](../development/linked-learning-workspace.md)で読者がコードを実行・停止・初期化し、曲線と各歩の損失を初期例と比較できる。動作はブラウザ内で完結し、初期例の不一致は章の検査で止める | 済 | ループ |

### 3.5 仕上げ（FN）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-FN-01 | 一貫性レビューは部ごとに読み、最後に部の要約と決めごとを並べて部をまたぐ食い違いを探す | 済 | ループ |
| FR-FN-02 | 自動で直すのは表記・用語・言い回し・図だけ。章をまたぐ食い違いは修正項目の候補にする（ループしない） | 済 | ループ |
| FR-FN-03 | 直したあとに機械の検査を全ページに通し、報告（指摘・直したことと差分・機械の検査・要確認の章・レビューごとの所見）を出す | 済 | `get_finish` |
| FR-FN-04 | 仕上げは人に返さず、修正のフェーズへ進む | 済 | ループ |

### 3.6 修正（RV）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-RV-01 | 入口（人・チャット・機械の検査・仕上げ・読者）からの指摘を、修正項目として 1 か所に並べる | 一部（読者の入口は 未：#129） | `list_revisions`・`get_revision` |
| FR-RV-02 | 人が修正項目を足す（直すページ・場所・問題・直し方）。足した項目は採用になる | 済 | `add_revision` |
| FR-RV-03 | 章をまるごと書き直す項目を足せる（章か表紙を 1 つ。執筆役が書き直す） | 済 | `add_revision` |
| FR-RV-04 | 機械の検査の誤りは採用で足し、もう出てこない誤りの項目は見送りにする。直すループの始めと、人が押したときに取り込む | 済 | `import_check_revisions` |
| FR-RV-05 | 仕上げと読者からの候補は、振り分け役が原稿と照らして 直す・重複・問題なし に分ける。著者には聞かない | 済 | ループ |
| FR-RV-06 | 採用した項目を、実行と同じ関門付きのループで 1 件ずつ直す。直る前からあった機械の検査の問題では落とさない | 済 | ループ |
| FR-RV-07 | 上限まで直らない項目は要確認にし、直すページを直す前に戻す | 済 | ループ |
| FR-RV-08 | 人は要確認と候補だけを見て、採用・見送り・やり直す・候補に戻す・直し方の書き直しを選ぶ | 済 | `update_revision` |
| FR-RV-09 | 採用した項目があり何も動いていなければ、見回りが直すループを起こす（本ごとに切り替え。既定はオン） | 済 | `update_book_settings` |

### 3.7 決めごと台帳（LG）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-LG-01 | 台帳は全フェーズで 1 つ。計画と章の合格は決定、仕上げと修正は候補で入れる | 済 | ループ |
| FR-LG-02 | 候補は原稿での回数と決定との矛盾で自動で振り分け、人には聞かない。前に残った候補は振り分け直せる | 済 | `triage_ledger` |
| FR-LG-03 | 決定を種類ごとに見て、値で探す。却下も見られる | 済 | `list_ledger_entries`・`get_ledger_entry` |
| FR-LG-04 | 候補を承認・まとめて承認・却下・書き換えできる。承認したら、本文のずれを直す修正項目を足す | 済 | `approve_ledger_entry`・`approve_all_ledger_entries`・`reject_ledger_entry`・`update_ledger_entry` |
| FR-LG-05 | 決定の値を差し替えると、前の値を使ってはいけない言い方にし、本文をそろえる修正項目を採用で足す | 済 | `replace_ledger_value` |

### 3.8 チャット（CH）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-CH-01 | どのページでも、開いている本について使い方と状態を聞ける。答えるのは同梱の使い方と本のフォルダだけを読むエージェント | 済 | `get_chat`・`send_chat_message` |
| FR-CH-02 | 修正のページでは、案（修正項目にする・章の書き直しにする・やり直す・見送る）を出し、人が押すと反映する。エージェントは原稿を直さない | 済 | `accept_chat_proposal` |
| FR-CH-03 | 要確認の項目を「チャットで相談する」で送ると、経過を読んで直らなかった理由を確かめ、案を出す | 済 | `send_chat_message` |

### 3.9 動かす・止める（OP）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-OP-01 | Start で本の状態から決まるフェーズを動かす。止めた・待っている実行は続きから | 済 | `start_loop`・`get_loop` |
| FR-OP-02 | Stop はノードの切れ目で止める。止めても原稿と記録は消えない | 済 | `stop_loop` |
| FR-OP-03 | 道具を更新したあと、動いているループを新しいコードで続きから動かす。サーバーが古いコードで動いていれば知らせる | 済 | `restart_loop`・`server` |
| FR-OP-04 | アプリ専用のログイン（サブスクリプションの長期トークン）を保存・確認・削除する。切れたらループは「ログイン待ち」で待つ | 済 | `get_agent_login`・`save_agent_login`・`verify_agent_login`・`clear_agent_login` |
| FR-OP-05 | 外の ID 提供元のアクセストークンと範囲（read・operate・admin）でログインする。画面はクッキー（この Mac の画面は提供元を通さない。外から開いた画面は提供元でログインし、トークンはサーバーが持つ）、書き換える操作の監査の記録 | 済（#151・#283） | `get_session`・`create_local_session`・`delete_session` |
| FR-OP-06 | 長く動く処理を仕事（job）として受け付け、変化を 1 本のイベントの流れで届ける | 一部（長い処理は全部仕事（#269）。ワーカーのプロセスへの移し替えは #270） | `list_jobs`・`get_job`・`cancel_job`・`list_events` |
| FR-OP-07 | エージェントが MCP から Web 画面と同じ操作をする（従来案の専用アプリと利用者向け CLI は当面見送り。[ADR 0108](../adr/0108-web-and-mcp.md)） | 未：#153 | 全部 |

### 3.10 実行の様子と記録（OB）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-OB-01 | 実行の一覧（状態・フェーズ・時刻・セッション・トークン・API 換算の額）を見る | 済 | `list_runs` |
| FR-OB-02 | 実行の概要・グラフの上の今の位置・最近の出来事を、変わったところだけ受け取りながら見る | 済 | `run_detail`・`list_events` |
| FR-OB-03 | トレース（スパン）とセッションの生ログを見る | 済 | `run_spans`・`session_log` |
| FR-OB-04 | メトリクス（時間・トークン・合格までの周の数）を見る | 済 | `run_metrics` |
| FR-OB-05 | エージェントが見に行った URL と検索語を、本ごとと本をまたいで一覧で見る。引用した資料に見に行った記録がないものも出す | 済 | `get_book_links`・`get_library_links` |
| FR-OB-06 | トレースを、仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧から開く。本 1 冊か全部の本（#380）を、章・役・結果・期間で絞り込み、単位 1 つのスパンの木と、周ごとの関門の判定と指摘を並べて見る（#349。実行が何日も続いても、なぜ不合格かにすぐ答える） | 済 | `list_traces`・`list_library_traces`・`get_trace` |
| FR-OB-07 | 全部の本の状態を 1 か所で見張る。本ごとにフェーズ・今のノードと役・待ち（利用枠と戻る時刻・あなたの番・素材）・脇に置いた章の数・あなたの番・控え（未設定・送っていない記録の数・送れなかった理由）・公開（出した時刻と、そのあとに直した記録の数）を並べ、待ちの種類で絞る（#379・#101） | 済 | `get_status` |
| FR-OB-08 | 本をまたいで、日ごと・本ごとのエージェントの費用（API 換算の額）とトークンを見る。日は読む人の時差で区切る。実行と、チャット・要件定義などの仕事の両方を数える。記録のファイルをその場で読む（[design/observability.md](../design/observability.md)、ADR 0092） | 済 | `get_daily_usage` |

### 3.11 成果物と公開（OU）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-OU-01 | 本のサイト（HTML ＋ Tailwind、図は PNG）を書き出し、画面から開く | 済 | `/api/v1/books/{book_id}/site/`（静的なファイル） |
| FR-OU-02 | 公開の設定（公開用リポジトリとサイトの URL）と、本ごとの公開用の名前を決める | 済 | `get_publish_settings`・`save_publish_settings`・`update_book_settings` |
| FR-OU-03 | 押したときだけ出す。テスト公開（preview）は本のバージョンから今の道具でページ・CSS・図を組み直したリリースを出し、公開（main）はテスト公開のリリースを作り直さずに上げる。前に出したリリースに戻せ、公開の先ごとに今出ているものと出した記録を見られる。トップは Reading Room。検索には載せない。ループは止めず、最後に記録したバージョンから作る | 済 | `publish_book`・`roll_back_book`・`get_deployments` |
| FR-OU-04 | PDF に書き出す（索引を含む） | 未：#128 | ― |

### 3.12 バージョンの記録（VH）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-VH-01 | 区切り（ループの前後・要件書と設計書の確定・章の試行・仕上げ・修正項目の結果・公開）ごとに、本のフォルダを git で記録する。ループは止めない | 済 | `list_versions` |
| FR-VH-02 | 本ごとの非公開リポジトリに控えを送る。新しい本では作るときに控えの先を作る。送れなければ次の区切りでまとめて送る | 済 | `get_backup`・`set_backup`・`create_backup_repository`・`push_backup` |
| FR-VH-03 | 前のバージョンに画面から戻す | 未（決めるのは #124） | ― |
| FR-VH-04 | 本のバージョンを指定して、章の並びと章の本文、進み具合（関門を通った章・脇に置いた章・仕上げ）を読める（約束 4。作業中のファイルではなく記録から読み、同じバージョンならいつ読んでも同じものが返る。評価の基盤があとから採点するため） | 済 | `list_version_chapters`・`get_version_chapter`・`get_version_progress` |
| FR-VH-05 | 本のバージョンの記録ごとに、本文が変わった章と、本文の差分（見出し・段落などのまとまりごと）を画面で見られる。公開に出した記録には印を付ける。本は直し続けるので、いつ何を直したかを見せて鮮度を伝える（#239） | 済 | `list_version_changes`・`get_version_chapter_diff` |

### 3.13 評価（EV）

| 番号 | 要件 | 状態 | API |
| --- | --- | --- | --- |
| FR-EV-01 | 公開の先（公開・テスト公開）に今出ている本のバージョンを、あとから章ごとに採点する。まずは本文だけから決まった手順で測る機械の採点（出典の密度・節の見出しの数・一文の長さ）。結果は評価の記録（約束 3）として観測に出し、採点は本を変えない（[design/evaluation.md](../design/evaluation.md) の移り方 3） | 済 | `evaluate_book` |
| FR-EV-02 | 「公開」で上げる前に、テスト公開に出ている本のバージョンの進み具合（脇に置いた章・まだの章・仕上げ）と機械の採点のまとめを、公開のボタンの近くに見せる。見せるだけで、公開は止めない（[design/delivery.md](../design/delivery.md) の公開の条件） | 済 | `get_publish_conditions` |
| FR-EV-03 | 公開の先に今出ている本を、LLM の採点役であとから章ごとに採点する（内容の正しさ・分かりやすさ・説明の流れ）。本番と同じサブスク（アプリのログイン）で、押したときだけ動かす。数分かかるので仕事として受け付け、採点の記録を残して読み返せる。成果物のページの「採点する」の欄から押し、物差しごとに最新の結果を章ごとに見る | 済 | `evaluate_book_with_llm`・`get_evaluations` |
| FR-EV-04 | 本の採点の記録を、実行ごと・物差しごとの点の推移として読み返せる。記録のファイルをその場で読んで集計し、置き場は増やさない（[design/evaluation.md](../design/evaluation.md) の置き場所と DuckDB、ADR 0092） | 済 | `get_score_trend` |
| FR-EV-05 | 認証済みの候補から役別設定を選び、決まった要件書（問題のセット。バージョンを持ち、書き換えない）から、モデルの組み合わせごとに実験の本を何冊かまとめて作り、要件書を確定して本づくりを始められる。実験の本は公開しない（ADR 0096・0098、#521〜#523） | 済 | `list_problem_sets`・`experiment_models`・`start_experiment` |
| FR-EV-06 | 実験の本は公開しないので、問題のセットの実験の本をまとめて、それぞれの最新の記録のバージョンで採点できる（機械はその場で、LLM は本ごとの仕事で）。採点役は本番の Opus に固定し、書き手のモデルを見せない（#536） | 済 | `evaluate_experiment`・`evaluate_experiment_with_llm` |
| FR-EV-07 | 問題のセットの実験の本を、1 冊ずつと、モデルの組み合わせごとに並べて比べられる：関門を通った章の割合・1 回目で通った割合・通った章あたりの試行・トークン・時間・最新の実験の採点（項目ごとの平均）。読むだけで、本も利用枠も使わない（#524） | 済 | `compare_experiment` |

### 3.14 まだ作っていない要件

| 番号 | 要件 | 状態 |
| --- | --- | --- |
| FR-RV-10 | 読者が本のページから指摘を送れる（受け取り口は Google Apps Script の案） | 未：#129 |
| FR-RV-11 | 月 1 回の更新のバッチ：参考文献の確かめ直しと、読者のフィードバックの回収 | 未：#134 |
| FR-BK-08 | 本を作るときに分野を選び、分野の違いを「分野の設定」に書く | 未：#133（構想は [roadmap/2026-11-20.md](roadmap/2026-11-20.md) の FR-60〜62） |
| FR-RQ-09 | 資格対策本で、出題目標を要件書に持ち、計画で章との対応表を作って機械で確かめる | 未：#84（構想は FR-70〜78） |

## 4. API の操作から要件を引く

`/api/v1` のすべての操作が、どれかの要件に当たる。当たらない操作は作らない。

| 操作 | 要件 |
| --- | --- |
| `health`・`server` | FR-OP-03 |
| `get_session`・`create_local_session`・`delete_session` | FR-OP-05 |
| `list_jobs`・`get_job`・`cancel_job`・`list_events` | FR-OP-06 |
| `list_books`・`create_book` | FR-BK-03・FR-BK-01・FR-BK-02 |
| `book_detail` | FR-BK-04・FR-PL-04 |
| `update_book`・`change_book_id`・`delete_book` | FR-BK-05・FR-BK-06・FR-BK-07 |
| `get_intake`・`answer`・`edit_draft` | FR-RQ-01〜FR-RQ-03・FR-RQ-05 |
| `place_resource`・`remove_resource` | FR-RQ-04 |
| `commit`・`assess_again`・`decide` | FR-RQ-06〜FR-RQ-08 |
| `list_requirements_versions`・`get_requirements_version` | FR-RQ-06 |
| `list_book_requirements` | FR-RQ-05 |
| `documents` | FR-PL-05 |
| `get_book_settings`・`update_book_settings` | FR-WR-08・FR-RV-09・FR-OU-02 |
| `list_chapters`・`get_chapter` | FR-WR-10 |
| `get_finish` | FR-FN-03 |
| `list_revisions`・`get_revision`・`add_revision`・`update_revision` | FR-RV-01〜FR-RV-03・FR-RV-08 |
| `import_check_revisions` | FR-RV-04 |
| `list_ledger_entries`・`get_ledger_entry`・`triage_ledger` | FR-LG-03・FR-LG-02 |
| `approve_ledger_entry`・`approve_all_ledger_entries`・`reject_ledger_entry`・`update_ledger_entry`・`replace_ledger_value` | FR-LG-04・FR-LG-05 |
| `get_chat`・`send_chat_message`・`accept_chat_proposal` | FR-CH-01〜FR-CH-03 |
| `start_loop`・`get_loop`・`stop_loop`・`restart_loop` | FR-OP-01〜FR-OP-03 |
| `get_agent_login`・`save_agent_login`・`verify_agent_login`・`clear_agent_login` | FR-OP-04 |
| `list_runs`・`run_detail`・`run_spans`・`session_log`・`run_metrics` | FR-OB-01〜FR-OB-04 |
| `get_book_links`・`get_library_links` | FR-OB-05 |
| `get_daily_usage` | FR-OB-08 |
| `list_traces`・`list_library_traces`・`get_trace` | FR-OB-06 |
| `get_status` | FR-OB-07 |
| `get_publish_settings`・`save_publish_settings`・`publish_book`・`roll_back_book`・`get_deployments` | FR-OU-02・FR-OU-03 |
| `list_versions`・`get_backup`・`set_backup`・`create_backup_repository`・`push_backup` | FR-VH-01・FR-VH-02 |
| `list_version_chapters`・`get_version_chapter`・`get_version_progress` | FR-VH-04 |
| `list_version_changes`・`get_version_chapter_diff` | FR-VH-05 |
| `evaluate_book` | FR-EV-01 |
| `get_publish_conditions` | FR-EV-02 |
| `evaluate_book_with_llm`・`get_evaluations` | FR-EV-03・FR-EV-01 |
| `get_score_trend` | FR-EV-04 |
| `list_problem_sets`・`experiment_models`・`start_experiment` | FR-EV-05 |
| `evaluate_experiment`・`evaluate_experiment_with_llm` | FR-EV-06 |
| `compare_experiment` | FR-EV-07 |

## 5. 決めていないこと

| こと | 推奨 | Issue |
| --- | --- | --- |
| 最初の 1 章（見本の章）だけ本人が見て OK を出すか | 出さない。人をループに戻すことになり、[ADR 0001](../adr/0001-human-on-the-loop.md) とぶつかる。気になる章は修正項目で直す | #132 |
| 前のバージョンに画面から戻す操作を作るか | 作る。ただし Stop したあとに限り、戻したことも記録の区切りにする | #124 |
| 演習問題と解答の検査、数式の表示を分野の設定でどう扱うか | 分野の設定を作る段（#133）でまとめて決める | #139 |

本ごとに Web・指定資料群の RAG・外部 MCP を併用できる。取得前に許可を判定し原文と版を照合する（[ADR 0113](../adr/0113-book-sources.md)）。
