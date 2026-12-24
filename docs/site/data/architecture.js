window.TC_DOCS = window.TC_DOCS || {};
window.TC_DOCS.architecture = {
 "columns": [
  {"id": "actor", "label": "人と起点", "folder": ""},
  {"id": "screen", "label": "画面", "folder": "clients/web/src"},
  {"id": "entry", "label": "API・組み立て", "folder": "entrypoints"},
  {"id": "application", "label": "ユースケース", "folder": "application"},
  {"id": "workflow", "label": "エンジン", "folder": "workflow"},
  {"id": "adapter", "label": "外とのつなぎ", "folder": "adapters"},
  {"id": "files", "label": "本のフォルダ", "folder": "books/<本>/"},
  {"id": "external", "label": "外部", "folder": ""}
 ],
 "kinds": [
  {"id": "actor", "label": "人・起点"},
  {"id": "screen", "label": "画面"},
  {"id": "entry", "label": "API・組み立て"},
  {"id": "application", "label": "ユースケース"},
  {"id": "workflow", "label": "エンジン"},
  {"id": "adapter", "label": "アダプター"},
  {"id": "files", "label": "ファイル"},
  {"id": "external", "label": "外部"}
 ],
 "components": [
  {"id": "author", "column": "actor", "row": 1, "name": "著者", "sub": "ブラウザで 127.0.0.1:8765", "code": [], "description": "道具を使う人（本人だけ）。すべての操作は 1 つの Web 画面から行い、ターミナルは使わない。"},
  {"id": "launchd", "column": "actor", "row": 4, "name": "launchd", "sub": "サーバーを常駐させる", "code": ["src/evertome/entrypoints/launchd.py"], "description": "Mac のログイン時に画面のサーバー（textbook serve）を起こし、落ちたら起こし直す。ループのプロセスはサーバーが起こすので、launchd は知らない。"},

  {"id": "screen_books", "column": "screen", "row": 0, "name": "本の一覧・本のトップ", "sub": "BooksPage・BookPage・ControlBar", "code": ["clients/web/src/pages/BooksPage.tsx", "clients/web/src/pages/BookPage.tsx", "clients/web/src/components/book/ControlBar.tsx"], "description": "本の一覧と新しい本。本のトップでは状態と進み具合、Start・Stop・新しいコードで続きから、を出す。3 秒ごとに本の状態を読み直す（useBook）。"},
  {"id": "screen_intake", "column": "screen", "row": 1, "name": "要件定義", "sub": "IntakePage", "code": ["clients/web/src/pages/IntakePage.tsx"], "description": "左に対話、右に要件書の下書き。答えを送ったあとは 1.2 秒ごとに状態を読み直し、考え中の表示とエージェントの答えを出す。"},
  {"id": "screen_runs", "column": "screen", "row": 3, "name": "実行・トレース", "sub": "RunsPage・OverviewPage・TracePage", "code": ["clients/web/src/pages/RunsPage.tsx", "clients/web/src/pages/OverviewPage.tsx", "clients/web/src/pages/TracePage.tsx", "clients/web/src/api/useRunData.ts"], "description": "実行の一覧、グラフの上の今の位置、スパンの木（トレース）。開いている実行は Server-Sent Events（EventSource）で変わったファイルだけを受け取る。"},
  {"id": "screen_finish", "column": "screen", "row": 4, "name": "仕上げ", "sub": "FinishPage", "code": ["clients/web/src/pages/FinishPage.tsx"], "description": "仕上げの報告（レビューの指摘、直したことと差分、機械の検査）を読む。ここで決めることはない（#41）。"},
  {"id": "screen_revise", "column": "screen", "row": 5, "name": "修正・決めごと台帳", "sub": "RevisePage", "code": ["clients/web/src/pages/RevisePage.tsx"], "description": "修正項目の一覧（候補・採用・直し中・要確認・直した・見送り）と、台帳の候補の承認・却下・書き換え。"},
  {"id": "screen_chat", "column": "screen", "row": 6, "name": "チャット欄", "sub": "ChatPanel（どのページでも）", "code": ["clients/web/src/components/layout/ChatPanel.tsx"], "description": "使い方の説明役。「修正」のページでは修正項目の案も出す。送ったあとは 1 秒ごとに読み直す。"},

  {"id": "api_guard", "column": "entry", "row": 0, "name": "RequestGuard", "sub": "Host・トークン・範囲", "code": ["src/evertome/entrypoints/api/security.py", "src/evertome/entrypoints/api/deps.py", "src/evertome/generation/adapters/auth/oidc.py"], "description": "Host が受け付ける名前でなければ 421。全部の操作で、ID 提供元のアクセストークン（Bearer）か画面のクッキーを確かめ、なければ 401、範囲（read・operate・admin）が足りなければ 403。クッキーで来た書き換えは送り元（Origin）も確かめる。書き換えは監査の記録に残す（#151）。"},
  {"id": "api_books", "column": "entry", "row": 1, "name": "routers/books", "sub": "一覧・作る・Start・Stop・site/", "code": ["src/evertome/entrypoints/api/routers/books.py"], "description": "本の一覧と詳細（見回りの状態を足す）、新しい本、Start・Restart・Stop、書き出した本（site/）の配信、成果物の一覧。"},
  {"id": "api_intake", "column": "entry", "row": 2, "name": "routers/intake", "sub": "対話・下書き・確定", "code": ["src/evertome/entrypoints/api/routers/intake.py"], "description": "要件定義の状態、答えを送る（裏で 1 ターン動かす）、下書きの書き換え、要件書のバージョンの確定（計画の実行を始める）。"},
  {"id": "api_jobs", "column": "entry", "row": 3, "name": "JobBoard・Worker", "sub": "仕事（長い処理）", "code": ["src/evertome/generation/application/jobs.py", "src/evertome/entrypoints/api/jobs.py", "src/evertome/entrypoints/worker.py"], "description": "要件定義とチャット欄のターン・見積もり・公開・控えなどを仕事として受け付け（202 と Location: /api/v1/jobs/{id}）、仕事の列（books/.server/queue/）に積む。別のプロセスのワーカー（evertome worker）が列から借りて動かす。記録は本の jobs/ に残し、列ごとに 1 つずつ動かす。止まったワーカーが借りていた仕事は、借りる期限が切れたところで失敗にする（#149・#270）。"},
  {"id": "api_finish", "column": "entry", "row": 4, "name": "routers/finish", "sub": "報告と差分", "code": ["src/evertome/entrypoints/api/routers/finish.py"], "description": "仕上げの状態と報告と差分を返す（読むだけ）。"},
  {"id": "api_revise", "column": "entry", "row": 5, "name": "routers/revisions・ledger", "sub": "修正項目・台帳", "code": ["src/evertome/entrypoints/api/routers/revisions.py", "src/evertome/entrypoints/api/routers/ledger.py"], "description": "修正項目の追加・状態・書き換え・自動で直すか・機械の検査の取り込み。台帳の承認・まとめて承認・振り分け直し・却下・書き換え。"},
  {"id": "api_chat", "column": "entry", "row": 6, "name": "routers/chat", "sub": "発言・案を採用", "code": ["src/evertome/entrypoints/api/routers/chat.py"], "description": "チャット欄の状態、発言を送る（裏で 1 ターン）、修正項目の案を採用の修正項目にする。"},
  {"id": "api_runs", "column": "entry", "row": 7, "name": "routers/runs", "sub": "実行を読む", "code": ["src/evertome/entrypoints/api/routers/runs.py"], "description": "runs/ を読むだけの API。実行の一覧・詳細・スパン（読んだ位置の cursor から続きを読む）・メトリクス・セッションのログ。"},
  {"id": "api_events", "column": "entry", "row": 8, "name": "routers/events", "sub": "変化のイベント・SSE", "code": ["src/evertome/entrypoints/api/routers/events.py", "src/evertome/generation/application/events.py", "src/evertome/generation/adapters/storage/changes.py"], "description": "GET /api/v1/events。ChangeWatcher が 1 秒ごとに本のフォルダの印（更新時刻と大きさ）を見回り、変わったところを通し番号付きのイベントにして、つないでいる入口に Server-Sent Events で送る。JSON で after より後を読むこともできる（#150）。"},
  {"id": "bootstrap", "column": "entry", "row": 9, "name": "bootstrap・cli", "sub": "open_book・make_supervisor", "code": ["src/evertome/entrypoints/bootstrap.py", "src/evertome/entrypoints/cli.py"], "description": "adapters を内側の約束に差し込む唯一の場所。open_book が本 1 冊ぶんの BookServices を、make_supervisor が見回りを組み立てる。cli は textbook コマンド（serve・loop・chapter・launchd）。"},

  {"id": "app_supervisor", "column": "application", "row": 0, "name": "Supervisor", "sub": "見回り：起こす・止める", "code": ["src/evertome/generation/application/supervisor.py"], "description": "本ごとに「動かしたいか」（control.json）を持ち、5 秒ごとに見回る。動かしたいのにループがいなければ起こし（新しい実行か続きか）、素材が置かれた・採用した修正項目がある本は自動で起こす。"},
  {"id": "app_next", "column": "application", "row": 1, "name": "app.py", "sub": "next_graph・make_app", "code": ["src/evertome/generation/application/app.py"], "description": "Start が始めるグラフを本の状態で決める（設計書がない・要件書が新しい → 計画、書き終えていない → 実行、仕上げていない → 仕上げ、それ以外 → 修正）。全フェーズのグラフ・役・関数を Registry に登録する。"},
  {"id": "app_intake", "column": "application", "row": 2, "name": "IntakeTurnRunner", "sub": "要件定義の 1 ターン", "code": ["src/evertome/generation/application/phases/requirements/turn.py", "src/evertome/generation/application/phases/requirements/spec.py"], "description": "答えを会話に足し、考え中の印を置いてエージェントに 1 ターン頼む。構造化した出力（メッセージ・質問・下書きの差分）を下書きと会話に書く。確定は要件書の形の検査を通ったときだけ。"},
  {"id": "app_records", "column": "application", "row": 4, "name": "Ledger・Revisions・Finishing", "sub": "状態のファイルの操作（ロック付き）", "code": ["src/evertome/generation/application/records.py"], "description": "台帳・修正項目・仕上げの状態を「読む → domain の規則で変える → 書く」。書く操作はすべて本ごとのロック（StateLock）の中で行う。"},
  {"id": "app_usecases", "column": "application", "row": 5, "name": "ledger.py・revisions.py", "sub": "承認・振り分け・取り込み", "code": ["src/evertome/generation/application/ledger.py", "src/evertome/generation/application/revisions.py"], "description": "台帳の候補の自動の振り分け（原稿での回数で決める）、承認して機械の検査を取り込む、機械の検査の誤りを採用の修正項目にする、画面に返す形。"},
  {"id": "app_chat", "column": "application", "row": 6, "name": "ChatTurnRunner", "sub": "チャット欄の 1 ターン", "code": ["src/evertome/generation/application/chat/turn.py"], "description": "開いているページに合わせて役を変え、読む道具だけのエージェントに 1 ターン頼む。「修正」のページでは修正項目の案を会話に残し、採用されたら source=chat の修正項目にする。"},
  {"id": "app_phases", "column": "application", "row": 7, "name": "phases/", "sub": "計画・実行・仕上げ・修正のグラフ", "code": ["src/evertome/generation/application/phases/plan/graphs.py", "src/evertome/generation/application/phases/write/graphs.py", "src/evertome/generation/application/phases/finish/graphs.py", "src/evertome/generation/application/phases/revise/graphs.py"], "description": "フェーズごとのグラフ（ノードとエッジ）、役（プロンプト・道具・モデル・構造化した出力）、関数のノード（進み具合・関門・台帳への記録）。フェーズどうしは互いを import しない。"},
  {"id": "app_checks", "column": "application", "row": 8, "name": "checks.py・site/", "sub": "機械の検査・ページを組む", "code": ["src/evertome/generation/application/checks.py", "src/evertome/generation/application/site/pages.py"], "description": "原稿・参考文献・見出し・図・台帳の言い方などを機械で確かめる。原稿の断片から、目次・出典番号・参考文献の一覧の付いたページを組む。"},

  {"id": "wf_loop", "column": "workflow", "row": 0, "name": "textbook loop", "sub": "ループのプロセス", "code": ["src/evertome/entrypoints/cli.py", "src/evertome/generation/application/loops.py"], "description": "見回りが別のセッションで起こすプロセス。run は新しい実行、daemon は続きがあれば再開し、なければ始める。グラフのバージョンが変わっていたら新しい実行にする。"},
  {"id": "wf_runner", "column": "workflow", "row": 2, "name": "Runner", "sub": "ノードを 1 つずつ進める", "code": ["src/evertome/workflow/runtime/runner.py"], "description": "今のノードを動かし（関数か、エージェントの口）、返った札でエッジを選んで次へ進む。ノードの切れ目ごとにチェックポイントを書き、STOP があれば止まる。子グラフはフレームを積んで入る。"},
  {"id": "wf_store", "column": "workflow", "row": 3, "name": "RunStore", "sub": "run.json・checkpoint.json", "code": ["src/evertome/workflow/runtime/run_store.py", "src/evertome/workflow/runtime/lock.py"], "description": "実行の記録（状態・結果・待ち）とチェックポイント（フレームの積み・今のノード・文脈・エッジの回数）を runs/<実行>/ に書く。runs/LOCK で同じ本の実行を 1 つにする。"},
  {"id": "wf_tracer", "column": "workflow", "row": 4, "name": "Tracer", "sub": "spans.jsonl・live.json", "code": ["src/evertome/workflow/tracing/tracer.py"], "description": "実行・グラフ・ノード・ツール・待ちをスパンにして spans.jsonl に足し、開いているスパンを live.json に書く。画面のトレースとメトリクスの元。"},
  {"id": "wf_limits", "column": "workflow", "row": 5, "name": "limits", "sub": "利用枠の上限で待つ", "code": ["src/evertome/workflow/runtime/limits.py"], "description": "RateLimited を受けたら、戻る時刻（分からなければ 30 分から倍々で最大 4 時間）まで待つ。1 時間より長い待ちと、6 回続けて動けないときは通知する。既定では止めない。"},
  {"id": "wf_control", "column": "workflow", "row": 6, "name": "StopControl", "sub": "STOP ファイルとシグナル", "code": ["src/evertome/workflow/runtime/control.py"], "description": "runs/STOP があるか、SIGTERM・SIGINT を受けたら、ノードの切れ目で止める（待っているあいだも確かめる）。"},

  {"id": "ad_library", "column": "adapter", "row": 0, "name": "Library", "sub": "BookCatalog の実装", "code": ["src/evertome/generation/adapters/storage/library.py"], "description": "books/ の下の、book.json があるフォルダ 1 つが 1 冊。登録の表は持たない。"},
  {"id": "ad_launcher", "column": "adapter", "row": 1, "name": "ProcessLauncher", "sub": "LoopLauncher の実装", "code": ["src/evertome/generation/adapters/process/launcher.py"], "description": "subprocess.Popen で textbook loop を別のセッションで起こす（サーバーが落ちても動き続ける）。macOS では caffeinate -is を前に付ける。出力は runs/loop.log。"},
  {"id": "ad_dialog", "column": "adapter", "row": 2, "name": "ClaudeDialog", "sub": "AgentDialog の実装", "code": ["src/evertome/generation/adapters/claude/dialog.py", "src/evertome/generation/adapters/claude/session.py"], "description": "自前の DialogRequest を ClaudeAgentOptions に組み替え、1 回のセッションを動かして DialogReply（構造化した出力）を返す。要件定義とチャット欄が使う。"},
  {"id": "ad_storage", "column": "adapter", "row": 4, "name": "storage/", "sub": "状態のファイルの読み書き", "code": ["src/evertome/generation/adapters/storage/plan.py", "src/evertome/generation/adapters/storage/progress.py", "src/evertome/generation/adapters/storage/ledger.py", "src/evertome/generation/adapters/storage/revisions.py", "src/evertome/generation/adapters/storage/finish.py", "src/evertome/generation/adapters/storage/conversations.py", "src/evertome/common/file_lock.py"], "description": "ports の Repository を JSON・JSONL のファイルで実装する。読み書きだけで規則は持たない。書き込みは一時ファイルからの置き換え。FileStateLock（fcntl.flock）がプロセスとスレッドの間を排他にする。"},
  {"id": "ad_executor", "column": "adapter", "row": 6, "name": "AgentNodeExecutor", "sub": "エージェントのノードを動かす", "code": ["src/evertome/generation/adapters/claude/executor.py", "src/evertome/generation/adapters/claude/hooks.py"], "description": "役から ClaudeAgentOptions を作り、セッションを動かす。ToolHooks がツールの呼び出しをスパンにし、守るファイルへの書き込みを止める。上限なら RateLimited、守るファイルが変われば violated（人が画面で書き換えるファイルは見比べない）。"},
  {"id": "ad_renderer", "column": "adapter", "row": 7, "name": "BrowserRenderer", "sub": "Renderer の実装", "code": ["src/evertome/generation/adapters/rendering/browser.py", "src/evertome/generation/adapters/rendering/screenshot.py"], "description": "ページの CSS を Tailwind の CLI で作り、図の HTML（1280×720）を Chromium で PNG にする。作り物の本では SimulatedRenderer に替わる（BookRenderer が呼ぶたびに選ぶ）。"},
  {"id": "ad_notify", "column": "adapter", "row": 8, "name": "notify/", "sub": "通知", "code": ["src/evertome/generation/adapters/notify/__init__.py"], "description": "実行の終わり・失敗・長い待ちを runs/notifications.jsonl に残し、macOS なら通知センターにも出す。通知の失敗では止めない。"},

  {"id": "fs_meta", "column": "files", "row": 0, "name": "book.json", "sub": "名前・作り物か・auto_revise", "code": [], "description": "本の名前、作った日、作り物のセッションで動かすか（simulate）、採用した修正項目を自動で直すか（auto_revise）。"},
  {"id": "fs_requirements", "column": "files", "row": 1, "name": "requirements/", "sub": "会話・下書き・バージョン", "code": [], "description": "要件定義の会話（conversation.jsonl）、下書き、確定した要件書のバージョン（versions/）、セッションの生ログ。"},
  {"id": "fs_design", "column": "files", "row": 2, "name": "design/", "sub": "outline・parts・v001.json", "code": [], "description": "計画フェーズの成果物。本の構成、部ごとの細分化、計画レビューの判定、確定した設計書（バージョン）、決めきれなかったこと（issues.md）。"},
  {"id": "fs_manuscript", "column": "files", "row": 3, "name": "manuscript/・figures/", "sub": "原稿・図・コード", "code": [], "description": "章ごとの本文の断片（draft.html）と参考文献（references.tsv）、図の元の HTML、章のコード。エージェントと一緒に読み書きする作業の場所。"},
  {"id": "fs_write", "column": "files", "row": 4, "name": "write/", "sub": "progress・ledger・rounds", "code": [], "description": "実行フェーズの記録。章ごとの状態（progress.json）、決めごと台帳（ledger.json）、周ごとの報告・判定・写し・差分（rounds/）。"},
  {"id": "fs_finish", "column": "files", "row": 5, "name": "finish/・revise/", "sub": "報告・修正項目", "code": [], "description": "仕上げの状態と報告、直す前の写しと差分。修正項目（revise/items.json）と、項目ごとの周の記録。"},
  {"id": "fs_chat", "column": "files", "row": 6, "name": "chat/", "sub": "チャット欄の会話", "code": [], "description": "チャット欄の会話（conversation.jsonl）と、採用した案の記録、セッションの生ログ。"},
  {"id": "fs_runs", "column": "files", "row": 7, "name": "runs/", "sub": "実行の記録・control・STOP", "code": [], "description": "実行ごとのフォルダ（run.json・checkpoint.json・graph.json・spans.jsonl・live.json・domain.json・sessions/）。見回りの状態（control.json）、止める印（STOP）、動いているプロセス（LOCK）、loop.log、notifications.jsonl。"},
  {"id": "fs_site", "column": "files", "row": 8, "name": "site/", "sub": "書き出した本", "code": [], "description": "読者向けの静的なサイト（ページ・CSS・図の PNG・書体）。手では直さない。画面の「成果物」から開ける。"},

  {"id": "ext_claude", "column": "external", "row": 2, "name": "Claude（Agent SDK）", "sub": "サブスクリプションの利用枠", "code": [], "description": "Claude Agent SDK が Claude Code を動かす。上限に達すると、戻る時刻を付けた失敗になる（アダプターが RateLimited に変える）。"},
  {"id": "ext_web", "column": "external", "row": 3, "name": "Web", "sub": "検索・取得", "code": [], "description": "計画・執筆・出典の検査・調査が、WebSearch と WebFetch で公式の資料を調べる。RAG は使わない。"},
  {"id": "ext_chromium", "column": "external", "row": 7, "name": "Chromium・Tailwind CLI", "sub": "Playwright・pytailwindcss", "code": [], "description": "図の PNG をヘッドレスの Chromium で撮り、ページの CSS を Tailwind の単体の CLI（v3.4.17 に固定）で作る。どちらも初回に自動で入れる。"},
  {"id": "ext_macos", "column": "external", "row": 8, "name": "macOS", "sub": "通知センター・caffeinate", "code": [], "description": "通知センターに通知を出す。ループが動いているあいだは caffeinate でスリープを防ぐ。"}
 ],
 "flows": [
  {
   "id": "create_book",
   "title": "新しい本を作る",
   "description": "本の一覧で題を入れて「作る」を押す",
   "steps": [
    {"from": "author", "to": "screen_books", "title": "題を入れて「作る」", "detail": "題と、作り物のセッションで試すか（simulate）を選ぶ。"},
    {"from": "screen_books", "to": "api_guard", "title": "POST /api/books", "detail": "本文は { name, slug }。画面のクッキーと Origin が付く。"},
    {"from": "api_guard", "to": "api_books", "title": "トークンと範囲を確かめる", "detail": "Host・クッキーかトークン（operate の範囲）・Origin が合えば create_book に渡す。どちらもなければ 401、範囲や送り元が違えば 403。"},
    {"from": "api_books", "to": "ad_library", "title": "catalog.create(name, simulate)", "detail": "BookCatalog の約束で呼ぶ。題が空なら 400、同じフォルダがあれば 409。"},
    {"from": "ad_library", "to": "fs_meta", "title": "book.json を書く", "detail": "題からフォルダ名を作り（パスに使えない文字だけ置き換える）、{ name, simulate, created_at } を書く。"},
    {"from": "api_books", "to": "app_supervisor", "title": "見回りの状態を足して返す", "detail": "book_summary（本・要件書の形・進み具合・素材・修正項目・仕上げ）に Supervisor.status を足す。"}
   ]
  },
  {
   "id": "intake_turn",
   "title": "要件定義の 1 ターン",
   "description": "要件定義の画面で、エージェントの質問に答える",
   "steps": [
    {"from": "screen_intake", "to": "api_intake", "title": "POST intake/answer", "detail": "本文は { answers（質問 ID ごとの答え）, text（自由に書いた文） }。鍵の確かめは deps.authorize。"},
    {"from": "api_intake", "to": "api_jobs", "title": "ターンを裏で始める", "detail": "考え中なら 409。仕事を記録して列に積み、すぐに仕事を返す（202）。ワーカーが列から借りて動かす。"},
    {"from": "api_jobs", "to": "app_intake", "title": "IntakeTurnRunner.answer", "detail": "open_book で組み立てた BookServices の intake と dialog を使う。"},
    {"from": "app_intake", "to": "fs_requirements", "title": "答えと考え中の印を書く", "detail": "conversation.jsonl に user の行を足し、busy の印を置く（サーバーが落ちて残った印は起動時に消す）。"},
    {"from": "app_intake", "to": "ad_dialog", "title": "dialog(prompt, DialogRequest)", "detail": "要件定義エージェント（Opus）。道具は WebSearch・WebFetch と、調べ物を任せる調査のサブエージェント（Sonnet）。出力の形は質問・下書きの差分・ready。"},
    {"from": "ad_dialog", "to": "ext_claude", "title": "1 回のセッションを動かす", "detail": "ClaudeAgentOptions に組み替える（permission_mode=dontAsk、設定ファイルを読まない）。生ログはターンごとに requirements/ の sessions/turn-NNN.jsonl に残す。"},
    {"from": "ext_claude", "to": "ext_web", "title": "テーマの今を調べる", "detail": "サブエージェントが公式の資料・バージョンを検索と取得で調べる。"},
    {"from": "app_intake", "to": "fs_requirements", "title": "下書きと答えを書く", "detail": "下書きに差分を重ねて保存し、agent の行（メッセージ・質問・差分・ready）を足す。考え中の印を消す。"},
    {"from": "screen_intake", "to": "api_intake", "title": "1.2 秒ごとに GET intake", "detail": "busy が消えたら、新しい質問の選択肢と下書きを描く。失敗していれば error を出す。"}
   ]
  },
  {
   "id": "commit_and_plan",
   "title": "要件書を確定して計画を始める",
   "description": "要件書の検査が通り「作る」を押す",
   "steps": [
    {"from": "screen_intake", "to": "api_intake", "title": "POST intake/commit", "detail": "下書きが要件書の形（必須の項目・矛盾）に通っていなければ 400 で問題を返す。"},
    {"from": "api_intake", "to": "app_intake", "title": "commit()", "detail": "検査を通ったときだけ、要件書のバージョンを確定する。"},
    {"from": "app_intake", "to": "fs_requirements", "title": "versions/ にバージョンを書く", "detail": "どのバージョンでどの実行が動いたかを追えるよう、全バージョンを残す。"},
    {"from": "api_intake", "to": "app_supervisor", "title": "start(book, fresh=True, graph=plan)", "detail": "ここで制御がグラフに移る。動いている実行があれば STOP を置いてから、新しい計画の実行にする。"},
    {"from": "app_supervisor", "to": "fs_runs", "title": "control.json を書く", "detail": "{ desired: running, fresh: true, graph: plan, last_spawn: 0 }。続けて tick_book で 1 回見回る。"},
    {"from": "app_supervisor", "to": "ad_launcher", "title": "spawn(book, run, plan)", "detail": "LoopLauncher の約束で呼ぶ。返ったプロセスの番号を control.json の pid に書く。"},
    {"from": "ad_launcher", "to": "wf_loop", "title": "python -m evertome loop … run --graph plan", "detail": "別のセッション（start_new_session）、作業の場所は本のフォルダ、出力は runs/loop.log。macOS では caffeinate -is を前に付ける。"},
    {"from": "wf_loop", "to": "wf_runner", "title": "Runner.start(plan)", "detail": "動かす前の検査（グラフの定義、役のスキル）をしてから、run.json・graph.json・最初のチェックポイントを書く。"}
   ]
  },
  {
   "id": "supervise",
   "title": "見回りがループを起こし直す",
   "description": "サーバーの再起動や、ループが落ちたあと",
   "steps": [
    {"from": "launchd", "to": "api_books", "title": "textbook serve を起こす", "detail": "起動時（lifespan）に、残った考え中の印を消し、見回りのタスクを始める。"},
    {"from": "api_books", "to": "app_supervisor", "title": "run_forever()（5 秒ごと）", "detail": "本ごとに tick_book。1 冊の誤りでほかの本の見回りを止めない。"},
    {"from": "app_supervisor", "to": "ad_library", "title": "catalog.books()", "detail": "books/ の下のフォルダを毎回読み直す（登録の表はない）。"},
    {"from": "app_supervisor", "to": "fs_runs", "title": "control.json と runs/LOCK を読む", "detail": "動かしたいか（desired）を読み、LOCK に書かれたプロセスが生きているかを LoopLauncher.alive で確かめる。"},
    {"from": "app_supervisor", "to": "fs_runs", "title": "最後の実行の状態を見る", "detail": "見ているグラフの最後の実行が stopped・paused・waiting・running なら続き、なければ新しい実行。落ちた直後は 60 秒空けてから起こす。"},
    {"from": "app_supervisor", "to": "ad_launcher", "title": "spawn(book, daemon, graph)", "detail": "Restart（新しいコードで続きから）のときも同じで、メッセージだけ「新しいコードで続きから動かしました」になる。"},
    {"from": "ad_launcher", "to": "wf_loop", "title": "textbook loop … daemon", "detail": "run_daemon が続きを探して再開する。グラフのバージョンが変わっていれば、前の実行をよけて新しい実行にする。"},
    {"from": "wf_loop", "to": "wf_store", "title": "Runner.resume：チェックポイントを読む", "detail": "フレームの積み・今のノード・文脈から続ける。保存したバージョンと今のグラフのバージョンが違えば GraphVersionChanged。"}
   ]
  },
  {
   "id": "write_chapter",
   "title": "章を書く（実行フェーズの 1 周）",
   "description": "実行のグラフ write と子グラフ chapter",
   "steps": [
    {"from": "wf_runner", "to": "app_phases", "title": "pick_chapter（関数）", "detail": "進み具合から次の章を選ぶ。要る素材が置かれていない章は素材待ちにして後回し。全章が合格か要確認になったら、表紙の本文（index）を選ぶ（#80）。"},
    {"from": "app_phases", "to": "fs_write", "title": "prepare_round：周を始める", "detail": "周の番号を進め、書く前の原稿を write/rounds/<章>/<試行>-<周>/ に写す（再検査の差分の元）。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "writer（エージェント）", "detail": "設計書の章、台帳（決定だけを全部押し込む）、前の周の指摘をプロンプトにする。Opus。道具は Read・Write・Edit・Web と textbook chapter。"},
    {"from": "ad_executor", "to": "ext_claude", "title": "セッション：原稿・図・コードを書く", "detail": "ToolHooks が write/・design/・requirements/ への書き込みを断る。フックをすり抜けて守るファイルが変わっていたら、札は violated になり、その周は無効。人が画面で書き換えるファイル（book.json・修正項目・台帳・要件定義・素材）は見比べない。"},
    {"from": "ext_claude", "to": "fs_manuscript", "title": "draft.html・references.tsv・図を書く", "detail": "書き終えたら、その章で決めたこと（台帳の候補）を構造化した出力で返す。"},
    {"from": "app_phases", "to": "ad_renderer", "title": "prepare_review：差分と書き出し", "detail": "書く役の差分（changes.diff）を作り、ページを組んで CSS と図の PNG を書き出す（検査役が見る）。"},
    {"from": "ad_renderer", "to": "ext_chromium", "title": "Tailwind で CSS、Chromium で PNG", "detail": "図の HTML は 1280×720。作り物の本では書き出しも作り物。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "content_reviewer・citation_reviewer", "detail": "2 つの検査役は書く道具を持たず、指摘ごとに修正担当・対象ページと根拠を返す。出典の検査役は Web で資料を開いて照らす。"},
    {"from": "wf_runner", "to": "app_checks", "title": "gate（関門・関数）", "detail": "機械の検査、2 つの判定（誤り 0 件、前の周の誤りが直った）、検査のあとに原稿が変わっていないか。執筆と改稿で同じ規則を使い、周ごとに判断を記録する。設計を直しても組立障害が残れば保留する。"},
    {"from": "app_phases", "to": "fs_write", "title": "record_passed：合格を記録", "detail": "ロックの中で章を passed にし、最後の周の台帳の候補を決定として入れる（矛盾したら入れずに conflicts.md）。不合格なら次の周、1 試行 2 周 × 2 試行で要確認。"},
    {"from": "wf_runner", "to": "wf_store", "title": "ノードごとにチェックポイント", "detail": "札でエッジを選び、checkpoint.json を書き、STOP がないかを確かめてから次のノードへ。"}
   ]
  },
  {
   "id": "rate_limit",
   "title": "利用枠の上限で待つ",
   "description": "エージェントのセッションが上限で断られた",
   "steps": [
    {"from": "ext_claude", "to": "ad_executor", "title": "上限で断られる", "detail": "セッションの結果が unavailable。戻る時刻と上限の種類が付くこともある。"},
    {"from": "ad_executor", "to": "wf_runner", "title": "RateLimited を投げる", "detail": "ノードは失敗にしない。実行器が受け取る。"},
    {"from": "wf_runner", "to": "wf_limits", "title": "decide_wait", "detail": "戻る時刻 + 60 秒まで。分からなければ 30 分から倍々で最大 4 時間。既定では一時停止しない（止めない）。"},
    {"from": "wf_runner", "to": "fs_runs", "title": "run.json を waiting にする", "detail": "wait_until と wait_reason を書く。画面には「待っています」と戻る時刻が出る。"},
    {"from": "wf_runner", "to": "ad_notify", "title": "長い待ちを知らせる", "detail": "1 時間より長い待ち、同じノードで 6 回続けて動けないとき。"},
    {"from": "ad_notify", "to": "ext_macos", "title": "通知センター", "detail": "notifications.jsonl にも必ず残す。"},
    {"from": "wf_runner", "to": "wf_control", "title": "60 秒ごとに時刻と STOP を確かめる", "detail": "待っているあいだに Stop されたら、待ちのスパンを中断にして止まる。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "同じノードを同じスパンでもう一度", "detail": "前の回のログは <ノード>-<スパン>-2.jsonl として残し、前の回が途中まで変えたファイルがあることをプロンプトの最後に書き足す。"}
   ]
  },
  {
   "id": "stop",
   "title": "Stop で止める",
   "description": "本のトップで Stop を押す",
   "steps": [
    {"from": "screen_books", "to": "api_books", "title": "POST /api/books/{id}/stop", "detail": "operate の範囲の鍵が要る（画面はクッキーと Origin）。"},
    {"from": "api_books", "to": "app_supervisor", "title": "stop(book)", "detail": "止める印を置き、control.json を desired=stopped にする。見回りはもう起こさない。"},
    {"from": "app_supervisor", "to": "fs_runs", "title": "runs/STOP を置く", "detail": "ループのプロセスには直接触らない（シグナルを送らない）。"},
    {"from": "wf_runner", "to": "wf_control", "title": "ノードの切れ目で STOP を見る", "detail": "今のノード（エージェントのセッション）は最後まで動かし、終わってから止まる。"},
    {"from": "wf_runner", "to": "fs_runs", "title": "run.json を stopped にする", "detail": "開いているスパンを中断にして閉じる。次の Start（続き）では、STOP を消してから daemon で起こす。"}
   ]
  },
  {
   "id": "finish",
   "title": "仕上げて修正のフェーズへ",
   "description": "全章を書き終えたら、見回りが続けて仕上げを始める（#41）",
   "steps": [
    {"from": "wf_runner", "to": "app_phases", "title": "load_finish・pick_group", "detail": "前の仕上げの記録をよけ、直す前の写しを取り、読む単位を部ごとに決める（付録と表紙は最後に 1 つ）。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "部ごとの一貫性レビュー・図のレビュー", "detail": "読むだけの道具。指摘・部の要約・台帳の決めごとを返す。決めごとは台帳の候補になる。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "全体を照らすレビュー", "detail": "部ごとの要約と決めごとを並べて、部をまたぐ食い違いを探し、怪しいところだけ原文で確かめる。"},
    {"from": "app_phases", "to": "fs_finish", "title": "merge_findings", "detail": "直すもの（表記・用語・言い回し・図）と人が判断するもの（食い違い）に分ける。人が判断するものは修正項目の候補にする。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "仕上げエージェント（束ごと）", "detail": "Sonnet。指摘どおりに表記・言い回し・図を直す。範囲の外は変えない。"},
    {"from": "app_phases", "to": "fs_finish", "title": "finish_checks・write_report", "detail": "直した差分（changes.diff）を作り、機械の検査を全ページに 1 回通し、報告を書き、finish/state.json を completed にして終わる（人に返さない）。"},
    {"from": "app_phases", "to": "app_records", "title": "Finishing.mark_completed()", "detail": "ロックの中で completed にする。ここから修正フェーズ（next_graph が revise を返す）。実行と仕上げには戻らない。"},
    {"from": "author", "to": "screen_finish", "title": "報告を読む（任意）", "detail": "指摘、直したことと差分、機械の検査、要確認の章。ここで決めることはない。判断の要る指摘は修正項目の候補になっている。"}
   ]
  },
  {
   "id": "approve_ledger",
   "title": "台帳の候補を承認する",
   "description": "修正の画面で、人に聞く候補を承認する",
   "steps": [
    {"from": "screen_revise", "to": "api_revise", "title": "POST ledger/{entry}/approve", "detail": "矛盾する決定を置き換えて承認するなら ?replace=true。"},
    {"from": "api_revise", "to": "app_usecases", "title": "approve_and_import", "detail": "承認と取り込みを 1 つの手順にまとめたもの。"},
    {"from": "app_usecases", "to": "app_records", "title": "Ledger.approve(entry, replace)", "detail": "ロックの中で、domain の規則（approve_entry）で候補を決定にする。矛盾すれば LedgerError → 400。"},
    {"from": "app_records", "to": "ad_storage", "title": "LedgerFile.save", "detail": "write/ledger.json を一時ファイルから置き換える。"},
    {"from": "app_usecases", "to": "app_checks", "title": "import_check_candidates", "detail": "全章に、原稿と参考文献だけで確かめられる検査を動かす（ページ・図は書き出さない）。"},
    {"from": "app_usecases", "to": "fs_finish", "title": "ずれを採用の修正項目にする", "detail": "決めごとの「使ってはいけない言い方」が本文にあれば、正しい値と部ごとに 1 件の修正項目（source=check、採用）を足す。"},
    {"from": "app_supervisor", "to": "ad_launcher", "title": "見回りが修正の実行を起こす", "detail": "仕上げた本で、何も動いておらず、auto_revise がオンなら、次の見回りで revise の新しい実行を始める。"}
   ]
  },
  {
   "id": "revise_loop",
   "title": "修正項目を直す（修正フェーズ）",
   "description": "グラフ revise と子グラフ revision",
   "steps": [
    {"from": "wf_runner", "to": "app_phases", "title": "load_revisions", "detail": "機械の検査を取り込み直し、前の実行で直し中のまま残った項目を採用に戻す。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "振り分け役（12 件ずつ）", "detail": "読者と仕上げから届いた候補を原稿と照らし、fix → 採用、duplicate・not_a_problem → 見送り、ask → 問い・案・おすすめを付けて候補のまま。"},
    {"from": "app_phases", "to": "fs_finish", "title": "pick_revision：次の項目", "detail": "採用した項目を古い順に。章をまたぐ項目は、関わるページを 1 回の試行で直す。"},
    {"from": "wf_runner", "to": "ad_executor", "title": "直す役 → 2 つの検査役", "detail": "直す役は対象の項目だけを直す。検査役は項目が直ったかと、差分が新しい誤りを入れていないかを見る。"},
    {"from": "wf_runner", "to": "app_checks", "title": "revision_gate", "detail": "直す前からあった機械の検査の問題では落とさない（baseline.json と比べ、新しく出た問題だけで落とす）。"},
    {"from": "app_phases", "to": "fs_finish", "title": "record_fixed・record_unfixed", "detail": "直った → fixed。上限まで直らなければ needs_human にして、直すページを直す前の写しに戻す。"},
    {"from": "app_phases", "to": "fs_write", "title": "直す役の決めごとを台帳の候補に", "detail": "直した項目の直す役が返した決めごとは候補として足し、すぐに振り分ける。"}
   ]
  },
  {
   "id": "chat_proposal",
   "title": "チャット欄で直しを頼む",
   "description": "「修正」のページでチャット欄に書く",
   "steps": [
    {"from": "screen_chat", "to": "api_chat", "title": "POST chat/message", "detail": "本文は { text, answers, page }。page は今開いている画面のページ。空なら 400、考え中なら 409。"},
    {"from": "api_chat", "to": "api_jobs", "title": "ターンを裏で始める", "detail": "要件定義と同じ JobBoard（列は別）。動かすのはワーカー。"},
    {"from": "api_jobs", "to": "app_chat", "title": "ChatTurnRunner.send", "detail": "ページが「修正」なら修正の聞き取り役も兼ねる。それ以外のページで返った案は捨てる。"},
    {"from": "app_chat", "to": "ad_dialog", "title": "dialog（読む道具だけ）", "detail": "道具は Read・Glob・Grep。作業の場所は本のフォルダで、README と docs も読める。案の直すページは設計書にあるページだけ（enum）。"},
    {"from": "app_chat", "to": "fs_chat", "title": "答えと案を会話に残す", "detail": "案には c002-1 の形の ID を付ける。"},
    {"from": "screen_chat", "to": "api_chat", "title": "POST chat/proposals/{id}/accept", "detail": "「修正項目にする」を押す。同じ案は 2 回は修正項目にしない。"},
    {"from": "app_chat", "to": "app_records", "title": "Revisions.add(source=chat)", "detail": "あなたが確かめたので、はじめから採用。チャットのエージェント自身は原稿を書き換えない。"}
   ]
  },
  {
   "id": "watch_run",
   "title": "実行を画面で見る",
   "description": "実行のページを開いておく",
   "steps": [
    {"from": "wf_runner", "to": "wf_tracer", "title": "ノード・ツール・待ちをスパンにする", "detail": "OpenTelemetry の GenAI の名前に寄せた属性（モデル、トークン、ツール）を付ける。"},
    {"from": "wf_tracer", "to": "fs_runs", "title": "spans.jsonl に足し、live.json を書く", "detail": "終わったスパンは 1 行ずつ追記、開いているスパンは live.json に置き換えで書く。"},
    {"from": "screen_runs", "to": "api_events", "title": "GET /api/v1/events?after=…", "detail": "画面全体で 1 本の EventSource を開く（clients/web/src/api/useEvents.ts）。先に JSON で今の番号を受け取り、その続きから流してもらう。"},
    {"from": "api_events", "to": "fs_runs", "title": "変わったところを見つける", "detail": "1 秒ごとに、新しい 3 つの実行の run.json・graph.json・checkpoint.json・live.json・domain.json・spans.jsonl の更新時刻と大きさを比べ、run.updated・run.spans_appended を出す。"},
    {"from": "screen_runs", "to": "api_runs", "title": "知らせの来たものだけ読み直す", "detail": "run.updated なら概要を、run.spans_appended なら持っている cursor から先のスパンだけを読む。ブラウザを閉じれば切れる。読むだけなので、実行には影響しない。"}
   ]
  }
 ]
};
