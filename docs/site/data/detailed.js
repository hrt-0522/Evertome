window.TC_DOCS = window.TC_DOCS || {};
window.TC_DOCS.detailed = {
 "classDiagrams": [
  {
   "id": "storage-ports",
   "title": "保存の約束と実装",
   "description": "BookServices が持つ保存の口。application は Protocol（約束）だけを知り、ファイルで実装したクラスは entrypoints/bootstrap.py の open_book が差し込む。台帳・修正項目・仕上げの状態は、application の Ledger・Revisions・Finishing がロックを付けて包む。",
   "classes": [
    {
     "name": "BookServices",
     "col": 2.5,
     "row": 0,
     "show": "fields",
     "maxLines": 14
    },
    {
     "name": "Ledger",
     "col": 3,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "Revisions",
     "col": 4,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "Finishing",
     "col": 5,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "PlanRepository",
     "col": 0,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "RoundsRepository",
     "col": 1,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "ProgressRepository",
     "col": 2,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "LedgerRepository",
     "col": 3,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "RevisionRepository",
     "col": 4,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "FinishRepository",
     "col": 5,
     "row": 2,
     "show": "methods"
    },
    {
     "name": "PlanStore",
     "col": 0,
     "row": 3,
     "show": "name"
    },
    {
     "name": "ChapterRoundsRepository",
     "col": 1,
     "row": 3,
     "show": "methods"
    },
    {
     "name": "ProgressStore",
     "col": 2,
     "row": 3,
     "show": "name"
    },
    {
     "name": "RoundsStore",
     "col": 1,
     "row": 4,
     "show": "name"
    },
    {
     "name": "ChapterRounds",
     "col": 0,
     "row": 5,
     "show": "name"
    },
    {
     "name": "LedgerFile",
     "col": 3,
     "row": 3,
     "show": "name"
    },
    {
     "name": "RevisionFile",
     "col": 4,
     "row": 3,
     "show": "name"
    },
    {
     "name": "FinishFile",
     "col": 5,
     "row": 3,
     "show": "name"
    },
    {
     "name": "FinishSnapshot",
     "col": 1,
     "row": 5,
     "show": "name"
    },
    {
     "name": "RevisionRounds",
     "col": 2,
     "row": 5,
     "show": "name"
    }
   ],
   "relations": [
    {
     "from": "BookServices",
     "to": "PlanRepository",
     "type": "has",
     "label": "plan"
    },
    {
     "from": "BookServices",
     "to": "ProgressRepository",
     "type": "has",
     "label": "progress"
    },
    {
     "from": "BookServices",
     "to": "ChapterRoundsRepository",
     "type": "has",
     "label": "chapter_rounds"
    },
    {
     "from": "BookServices",
     "to": "RoundsRepository",
     "type": "has",
     "label": "finish_snapshot・revision_rounds()"
    },
    {
     "from": "BookServices",
     "to": "Ledger",
     "type": "has",
     "label": "ledger"
    },
    {
     "from": "BookServices",
     "to": "Revisions",
     "type": "has",
     "label": "revisions"
    },
    {
     "from": "BookServices",
     "to": "Finishing",
     "type": "has",
     "label": "finish"
    },
    {
     "from": "Ledger",
     "to": "LedgerRepository",
     "type": "has",
     "label": "repository"
    },
    {
     "from": "Revisions",
     "to": "RevisionRepository",
     "type": "has",
     "label": "repository"
    },
    {
     "from": "Finishing",
     "to": "FinishRepository",
     "type": "has",
     "label": "repository"
    },
    {
     "from": "Finishing",
     "to": "ProgressRepository",
     "type": "has",
     "label": "progress"
    },
    {
     "from": "ChapterRoundsRepository",
     "to": "RoundsRepository",
     "type": "extends"
    },
    {
     "from": "PlanStore",
     "to": "PlanRepository",
     "type": "implements"
    },
    {
     "from": "ProgressStore",
     "to": "ProgressRepository",
     "type": "implements"
    },
    {
     "from": "RoundsStore",
     "to": "RoundsRepository",
     "type": "implements"
    },
    {
     "from": "ChapterRounds",
     "to": "ChapterRoundsRepository",
     "type": "implements"
    },
    {
     "from": "ChapterRounds",
     "to": "RoundsStore",
     "type": "extends"
    },
    {
     "from": "LedgerFile",
     "to": "LedgerRepository",
     "type": "implements"
    },
    {
     "from": "RevisionFile",
     "to": "RevisionRepository",
     "type": "implements"
    },
    {
     "from": "FinishFile",
     "to": "FinishRepository",
     "type": "implements"
    },
    {
     "from": "FinishSnapshot",
     "to": "RoundsStore",
     "type": "extends"
    },
    {
     "from": "RevisionRounds",
     "to": "RoundsStore",
     "type": "extends"
    }
   ]
  },
  {
   "id": "other-ports",
   "title": "対話・書き出し・ロック・本の一覧・プロセスの約束と実装",
   "description": "外とつながるものはどれも domain/ports.py の Protocol を通す。テストでは偽物に取り替え、作り物の本では BookRenderer が呼ぶたびに作り物の書き出しを選ぶ。",
   "classes": [
    {
     "name": "AgentDialog",
     "col": 0.5,
     "row": 0,
     "show": "methods"
    },
    {
     "name": "DialogRequest",
     "col": 0,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "DialogReply",
     "col": 1,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "ClaudeDialog",
     "col": 0.5,
     "row": 2,
     "show": "name"
    },
    {
     "name": "Renderer",
     "col": 2,
     "row": 0,
     "show": "methods"
    },
    {
     "name": "BookRenderer",
     "col": 2,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "BrowserRenderer",
     "col": 2,
     "row": 2,
     "show": "name"
    },
    {
     "name": "SimulatedRenderer",
     "col": 3,
     "row": 2,
     "show": "name"
    },
    {
     "name": "StateLock",
     "col": 3,
     "row": 0,
     "show": "methods"
    },
    {
     "name": "FileStateLock",
     "col": 3,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "ConversationRepository",
     "col": 4.5,
     "row": 0,
     "show": "both"
    },
    {
     "name": "IntakeRepository",
     "col": 4,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "ChatRepository",
     "col": 5,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "ConversationStore",
     "col": 4.5,
     "row": 2,
     "show": "name"
    },
    {
     "name": "IntakeStore",
     "col": 4,
     "row": 3,
     "show": "name"
    },
    {
     "name": "ChatStore",
     "col": 5,
     "row": 3,
     "show": "name"
    },
    {
     "name": "BookCatalog",
     "col": 6,
     "row": 0,
     "show": "both"
    },
    {
     "name": "Library",
     "col": 6,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "LoopLauncher",
     "col": 7,
     "row": 0,
     "show": "methods"
    },
    {
     "name": "ProcessLauncher",
     "col": 7,
     "row": 1,
     "show": "both"
    },
    {
     "name": "Book",
     "col": 6.5,
     "row": 2,
     "show": "fields"
    }
   ],
   "relations": [
    {
     "from": "ClaudeDialog",
     "to": "AgentDialog",
     "type": "implements"
    },
    {
     "from": "AgentDialog",
     "to": "DialogRequest",
     "type": "uses",
     "label": "受け取る"
    },
    {
     "from": "AgentDialog",
     "to": "DialogReply",
     "type": "uses",
     "label": "返す"
    },
    {
     "from": "BookRenderer",
     "to": "Renderer",
     "type": "implements"
    },
    {
     "from": "BookRenderer",
     "to": "BrowserRenderer",
     "type": "uses",
     "label": "本物"
    },
    {
     "from": "BookRenderer",
     "to": "SimulatedRenderer",
     "type": "uses",
     "label": "作り物の本"
    },
    {
     "from": "FileStateLock",
     "to": "StateLock",
     "type": "implements"
    },
    {
     "from": "IntakeRepository",
     "to": "ConversationRepository",
     "type": "extends"
    },
    {
     "from": "ChatRepository",
     "to": "ConversationRepository",
     "type": "extends"
    },
    {
     "from": "IntakeStore",
     "to": "ConversationStore",
     "type": "extends"
    },
    {
     "from": "ChatStore",
     "to": "ConversationStore",
     "type": "extends"
    },
    {
     "from": "IntakeStore",
     "to": "IntakeRepository",
     "type": "implements"
    },
    {
     "from": "ChatStore",
     "to": "ChatRepository",
     "type": "implements"
    },
    {
     "from": "Library",
     "to": "BookCatalog",
     "type": "implements"
    },
    {
     "from": "ProcessLauncher",
     "to": "LoopLauncher",
     "type": "implements"
    },
    {
     "from": "Library",
     "to": "Book",
     "type": "uses",
     "label": "返す"
    },
    {
     "from": "ProcessLauncher",
     "to": "Book",
     "type": "uses",
     "label": "起こす本"
    }
   ]
  },
  {
   "id": "application",
   "title": "画面のサーバーと application の部品",
   "description": "画面の API（ApiContext）は、見回り（Supervisor）と本の一覧と open_book を外から受け取る。ターンの役（IntakeTurnRunner・ChatTurnRunner）と見回りは、本ごとに open_book で組み立てた BookServices を使う。",
   "classes": [
    {
     "name": "ApiContext",
     "col": 1.5,
     "row": 0,
     "show": "both"
    },
    {
     "name": "RequestGuard",
     "col": 0,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "JobLane",
     "col": 1,
     "row": 1,
     "show": "both"
    },
    {
     "name": "Supervisor",
     "col": 2.6,
     "row": 1,
     "show": "both"
    },
    {
     "name": "BookStatus",
     "col": 3.7,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "IntakeTurnRunner",
     "col": 0,
     "row": 2,
     "show": "both"
    },
    {
     "name": "ChatTurnRunner",
     "col": 1,
     "row": 2,
     "show": "both"
    },
    {
     "name": "BookServices",
     "col": 2,
     "row": 2,
     "show": "name"
    },
    {
     "name": "BookCatalog",
     "col": 3,
     "row": 2,
     "show": "name"
    },
    {
     "name": "LoopLauncher",
     "col": 4,
     "row": 2,
     "show": "name"
    },
    {
     "name": "IntakeRepository",
     "col": 0,
     "row": 3,
     "show": "name"
    },
    {
     "name": "AgentDialog",
     "col": 1,
     "row": 3,
     "show": "name"
    }
   ],
   "relations": [
    {
     "from": "ApiContext",
     "to": "RequestGuard",
     "type": "has",
     "label": "guard"
    },
    {
     "from": "ApiContext",
     "to": "JobLane",
     "type": "has",
     "label": "intake_jobs・chat_jobs"
    },
    {
     "from": "ApiContext",
     "to": "Supervisor",
     "type": "has",
     "label": "supervisor"
    },
    {
     "from": "ApiContext",
     "to": "BookCatalog",
     "type": "has",
     "label": "catalog"
    },
    {
     "from": "ApiContext",
     "to": "BookServices",
     "type": "uses",
     "label": "open_book(root)"
    },
    {
     "from": "Supervisor",
     "to": "BookCatalog",
     "type": "has",
     "label": "catalog"
    },
    {
     "from": "Supervisor",
     "to": "LoopLauncher",
     "type": "has",
     "label": "launcher"
    },
    {
     "from": "Supervisor",
     "to": "BookServices",
     "type": "uses",
     "label": "open_book(root)"
    },
    {
     "from": "Supervisor",
     "to": "BookStatus",
     "type": "uses",
     "label": "返す"
    },
    {
     "from": "ChatTurnRunner",
     "to": "BookServices",
     "type": "has",
     "label": "services"
    },
    {
     "from": "ChatTurnRunner",
     "to": "AgentDialog",
     "type": "has",
     "label": "dialog"
    },
    {
     "from": "IntakeTurnRunner",
     "to": "IntakeRepository",
     "type": "has",
     "label": "store"
    },
    {
     "from": "IntakeTurnRunner",
     "to": "AgentDialog",
     "type": "has",
     "label": "dialog"
    }
   ]
  },
  {
   "id": "domain",
   "title": "domain のモデル",
   "description": "本の規則を持つ型。読み書きはしない（規則の関数は同じモジュールにあり、Ledger・Revisions などが呼ぶ）。状態の移り方は「状態遷移図」のタブにある。",
   "classes": [
    {
     "name": "Book",
     "col": 0,
     "row": 0,
     "show": "both"
    },
    {
     "name": "BookPaths",
     "col": 0,
     "row": 1,
     "show": "both",
     "maxLines": 16
    },
    {
     "name": "Progress",
     "col": 1,
     "row": 0,
     "show": "both"
    },
    {
     "name": "ChapterProgress",
     "col": 1,
     "row": 1,
     "show": "both"
    },
    {
     "name": "LedgerCandidate",
     "col": 2,
     "row": 0,
     "show": "fields"
    },
    {
     "name": "LedgerEntry",
     "col": 2,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "RevisionItem",
     "col": 3,
     "row": 0,
     "show": "both"
    }
   ],
   "relations": [
    {
     "from": "Book",
     "to": "BookPaths",
     "type": "uses",
     "label": "paths"
    },
    {
     "from": "Progress",
     "to": "ChapterProgress",
     "type": "has",
     "label": "chapters *"
    },
    {
     "from": "LedgerEntry",
     "to": "LedgerCandidate",
     "type": "extends"
    }
   ]
  },
  {
   "id": "workflow",
   "title": "エンジン（workflow）",
   "description": "グラフの型（Graph・Node・Edge）と役（Role）を Registry に登録し、Runner がノードを 1 つずつ進める。実行の記録とチェックポイントは RunStore、トレースは Tracer が書く。エージェントのノードは AgentNodeExecutor（adapters）に任せる。",
   "classes": [
    {
     "name": "DomainApp",
     "col": 0,
     "row": 0,
     "show": "fields"
    },
    {
     "name": "Registry",
     "col": 1.2,
     "row": 0,
     "show": "both"
    },
    {
     "name": "Runner",
     "col": 2.6,
     "row": 0,
     "show": "both",
     "maxLines": 14
    },
    {
     "name": "AgentNodeExecutor",
     "col": 3.8,
     "row": 0,
     "show": "methods"
    },
    {
     "name": "Graph",
     "col": 0.4,
     "row": 1,
     "show": "both"
    },
    {
     "name": "Role",
     "col": 1.5,
     "row": 1,
     "show": "fields",
     "maxLines": 14
    },
    {
     "name": "RunStore",
     "col": 3,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "Tracer",
     "col": 4.1,
     "row": 1,
     "show": "methods"
    },
    {
     "name": "NodeResult",
     "col": 5.2,
     "row": 1,
     "show": "fields"
    },
    {
     "name": "Node",
     "col": 0,
     "row": 2,
     "show": "fields"
    },
    {
     "name": "Edge",
     "col": 1,
     "row": 2,
     "show": "fields"
    },
    {
     "name": "RunRecord",
     "col": 2.4,
     "row": 2,
     "show": "fields",
     "maxLines": 13
    },
    {
     "name": "Checkpoint",
     "col": 3.4,
     "row": 2,
     "show": "fields"
    },
    {
     "name": "Span",
     "col": 4.6,
     "row": 2,
     "show": "both",
     "maxLines": 12
    },
    {
     "name": "NodeContext",
     "col": 1.2,
     "row": 3,
     "show": "fields"
    },
    {
     "name": "Frame",
     "col": 3.4,
     "row": 3,
     "show": "fields"
    }
   ],
   "relations": [
    {
     "from": "DomainApp",
     "to": "Registry",
     "type": "uses",
     "label": "build_registry()"
    },
    {
     "from": "Registry",
     "to": "Graph",
     "type": "has",
     "label": "graphs"
    },
    {
     "from": "Registry",
     "to": "Role",
     "type": "has",
     "label": "roles"
    },
    {
     "from": "Graph",
     "to": "Node",
     "type": "has",
     "label": "nodes"
    },
    {
     "from": "Graph",
     "to": "Edge",
     "type": "has",
     "label": "edges"
    },
    {
     "from": "Runner",
     "to": "Registry",
     "type": "has",
     "label": "registry"
    },
    {
     "from": "Runner",
     "to": "RunStore",
     "type": "has",
     "label": "store"
    },
    {
     "from": "Runner",
     "to": "Tracer",
     "type": "uses",
     "label": "実行ごとに作る"
    },
    {
     "from": "Runner",
     "to": "AgentNodeExecutor",
     "type": "has",
     "label": "agent_executor"
    },
    {
     "from": "RunStore",
     "to": "RunRecord",
     "type": "uses",
     "label": "run.json"
    },
    {
     "from": "RunStore",
     "to": "Checkpoint",
     "type": "uses",
     "label": "checkpoint.json"
    },
    {
     "from": "Checkpoint",
     "to": "Frame",
     "type": "has",
     "label": "frames *"
    },
    {
     "from": "Tracer",
     "to": "Span",
     "type": "has",
     "label": "open_spans"
    },
    {
     "from": "Runner",
     "to": "NodeContext",
     "type": "uses",
     "label": "ノードに渡す"
    },
    {
     "from": "NodeContext",
     "to": "Span",
     "type": "has",
     "label": "span"
    },
    {
     "from": "AgentNodeExecutor",
     "to": "NodeResult",
     "type": "uses",
     "label": "返す"
    }
   ]
  }
 ],
 "sequences": [
  {
   "id": "start-plan",
   "title": "要件書を確定して、計画のループが動き出すまで",
   "participants": [
    {
     "id": "screen",
     "label": "画面",
     "kind": "screen"
    },
    {
     "id": "api",
     "label": "routers/intake",
     "kind": "entry"
    },
    {
     "id": "intake",
     "label": "IntakeTurnRunner",
     "kind": "application"
    },
    {
     "id": "supervisor",
     "label": "Supervisor",
     "kind": "application"
    },
    {
     "id": "launcher",
     "label": "ProcessLauncher",
     "kind": "adapter"
    },
    {
     "id": "loop",
     "label": "textbook loop",
     "kind": "workflow"
    },
    {
     "id": "runner",
     "label": "Runner",
     "kind": "workflow"
    },
    {
     "id": "files",
     "label": "books/<本>/",
     "kind": "files"
    }
   ],
   "messages": [
    {
     "from": "screen",
     "to": "api",
     "text": "POST intake/commit",
     "explain": "画面の「作る」。鍵（範囲）と Origin は deps.authorize が先に確かめる。"
    },
    {
     "from": "api",
     "to": "intake",
     "text": "commit()",
     "explain": "open_book で組み立てた intake（IntakeStore）と dialog を持つ役を作り、確定を頼む。"
    },
    {
     "from": "intake",
     "to": "files",
     "text": "requirements/versions/ にバージョンを書く",
     "explain": "下書きが要件書の形（必須の項目・矛盾）に通ったときだけ。通らなければ ValueError → 400。"
    },
    {
     "from": "intake",
     "to": "api",
     "text": "バージョン",
     "kind": "return"
    },
    {
     "from": "api",
     "to": "supervisor",
     "text": "start(book, fresh=True, graph=plan)",
     "explain": "要件書が変わったので、計画を新しい実行で始める。"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "control.json：desired=running, fresh, graph=plan",
     "explain": "「動かしたい」を書く。動いているループがあれば runs/STOP を置き、ノードの切れ目で止めてから新しく始める。"
    },
    {
     "from": "supervisor",
     "to": "supervisor",
     "text": "tick_book(book)",
     "kind": "self",
     "explain": "その場で 1 回見回る。ループがいないので、新しい実行を起こす。"
    },
    {
     "from": "supervisor",
     "to": "launcher",
     "text": "spawn(book, run, plan)",
     "explain": "LoopLauncher の約束で呼ぶ。"
    },
    {
     "from": "launcher",
     "to": "loop",
     "text": "Popen(python -m textbook_creator loop --book … run --graph plan)",
     "kind": "async",
     "explain": "別のセッションで起こし、出力は runs/loop.log に足す。サーバーとは別のプロセスになる。"
    },
    {
     "from": "launcher",
     "to": "supervisor",
     "text": "pid",
     "kind": "return"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "control.json：last_spawn, pid, message",
     "explain": "「新しい実行を始めました」。画面は 3 秒ごとにこの状態を読む。"
    },
    {
     "from": "supervisor",
     "to": "api",
     "text": "BookStatus",
     "kind": "return"
    },
    {
     "from": "api",
     "to": "screen",
     "text": "{ version, status }",
     "kind": "return"
    },
    {
     "from": "loop",
     "to": "runner",
     "text": "Runner.start(plan)",
     "explain": "make_runner が本の BookServices を開き、作り物かどうかでエージェントの口を選ぶ。"
    },
    {
     "from": "runner",
     "to": "files",
     "text": "runs/LOCK・run.json・graph.json・checkpoint.json",
     "explain": "動かす前の検査（グラフの定義、役のスキル）を通してから書く。LOCK で同じ本の実行を 1 つにする。"
    },
    {
     "from": "runner",
     "to": "runner",
     "text": "loop：ノードを 1 つずつ",
     "kind": "self",
     "explain": "ここから先は「エージェントのノードを 1 つ動かす」の図。"
    }
   ]
  },
  {
   "id": "agent-node",
   "title": "Runner がエージェントのノードを 1 つ動かす",
   "participants": [
    {
     "id": "runner",
     "label": "Runner",
     "kind": "workflow"
    },
    {
     "id": "tracer",
     "label": "Tracer",
     "kind": "workflow"
    },
    {
     "id": "executor",
     "label": "AgentNodeExecutor",
     "kind": "adapter"
    },
    {
     "id": "hooks",
     "label": "ToolHooks",
     "kind": "adapter"
    },
    {
     "id": "claude",
     "label": "Claude（Agent SDK）",
     "kind": "external"
    },
    {
     "id": "role",
     "label": "役（phases/）",
     "kind": "application"
    },
    {
     "id": "store",
     "label": "RunStore",
     "kind": "workflow"
    }
   ],
   "frames": [
    {
     "type": "loop",
     "label": "ツールを呼ぶたびに",
     "from": 6,
     "to": 8
    },
    {
     "type": "alt",
     "label": "利用枠の上限",
     "from": 10,
     "to": 12
    }
   ],
   "messages": [
    {
     "from": "runner",
     "to": "tracer",
     "text": "start_span(node)",
     "explain": "ノードのスパンを開く（親はグラフのスパン）。"
    },
    {
     "from": "runner",
     "to": "executor",
     "text": "await executor(NodeContext, Role)",
     "explain": "NodeContext には実行の ID、文脈の写し、作業の場所、スパン、BookServices が入る。"
    },
    {
     "from": "executor",
     "to": "role",
     "text": "protected_paths(ctx)・prompt(ctx)",
     "explain": "役が、書き換えてはいけない場所とプロンプトを決める。前の回のログがあれば（上限のあとのやり直し）、その場所をプロンプトの最後に足す。"
    },
    {
     "from": "executor",
     "to": "hooks",
     "text": "ToolHooks(守る場所, スパン)",
     "explain": "ツールの呼び出しをスパンにし、守る場所への書き込みを止めるフック。"
    },
    {
     "from": "executor",
     "to": "claude",
     "text": "session(prompt, ClaudeAgentOptions)",
     "explain": "モデル・道具・最大ターン・構造化した出力の形・フック。生ログは runs/<実行>/sessions/<ノード>-<スパン>.jsonl。"
    },
    {
     "from": "claude",
     "to": "claude",
     "text": "考える・ツールを使う",
     "kind": "self",
     "explain": "Read・Write・Web など、役に許された道具だけ。"
    },
    {
     "from": "claude",
     "to": "hooks",
     "text": "PreToolUse",
     "explain": "守る場所への Write・Edit や、その名前を含む Bash は断る（断ったことをスパンに残す）。"
    },
    {
     "from": "hooks",
     "to": "tracer",
     "text": "execute_tool のスパン",
     "explain": "ツールの名前・入力の要約・結果の大きさ。"
    },
    {
     "from": "claude",
     "to": "hooks",
     "text": "PostToolUse",
     "explain": "ツールのスパンを閉じる。"
    },
    {
     "from": "claude",
     "to": "executor",
     "text": "SessionOutcome（状態・構造化した出力・トークン）",
     "kind": "return"
    },
    {
     "from": "executor",
     "to": "runner",
     "text": "raise RateLimited(戻る時刻)",
     "kind": "return",
     "explain": "状態が unavailable のとき。ノードは失敗にしない。"
    },
    {
     "from": "runner",
     "to": "runner",
     "text": "decide_wait → 待つ → 同じノードをもう一度",
     "kind": "self",
     "explain": "run.json を waiting にし、60 秒ごとに時刻と STOP を確かめる。長い待ちは通知する。"
    },
    {
     "from": "runner",
     "to": "executor",
     "text": "await executor(…)（2 回目）",
     "explain": "同じスパンで動かし直す。前の回のログは -2.jsonl として残る。"
    },
    {
     "from": "executor",
     "to": "executor",
     "text": "守るファイルが変わったか（前後の更新時刻）",
     "kind": "self",
     "explain": "フックで止められない経路の書き換えも、ここで見つけて violated にし、変わったファイルの名前を知らせに書く。人が画面でいつでも書き換えるファイル（役の shared_paths：book.json・revise/・write/ledger.json・requirements/・assets/）は見比べない（#43）。"
    },
    {
     "from": "executor",
     "to": "role",
     "text": "output_handler(ctx, 構造化した出力)",
     "explain": "役が出力を読み、報告や判定をファイルに書いて札（done など）を決める。"
    },
    {
     "from": "executor",
     "to": "runner",
     "text": "NodeResult(札, 文脈の更新, 属性)",
     "kind": "return"
    },
    {
     "from": "runner",
     "to": "runner",
     "text": "select_edge(札, 条件)",
     "kind": "self",
     "explain": "宣言していない札なら誤り。定義した順に見て、札と条件（rounds_left など）が合う最初の 1 本を通る。"
    },
    {
     "from": "runner",
     "to": "tracer",
     "text": "span.end(ok・error)",
     "explain": "札・通ったエッジ・メモを属性に書き、spans.jsonl に足す。"
    },
    {
     "from": "runner",
     "to": "store",
     "text": "save_checkpoint",
     "explain": "次のノード・文脈・エッジの回数。ここで落ちても、続きから動かせる。"
    },
    {
     "from": "runner",
     "to": "runner",
     "text": "STOP があれば止まる",
     "kind": "self",
     "explain": "なければ次のノードへ。"
    }
   ]
  },
  {
   "id": "supervisor-tick",
   "title": "見回りの 1 回（tick_book）",
   "participants": [
    {
     "id": "supervisor",
     "label": "Supervisor",
     "kind": "application"
    },
    {
     "id": "services",
     "label": "BookServices",
     "kind": "application"
    },
    {
     "id": "launcher",
     "label": "LoopLauncher",
     "kind": "adapter"
    },
    {
     "id": "files",
     "label": "runs/",
     "kind": "files"
    }
   ],
   "frames": [
    {
     "type": "opt",
     "label": "idle で、実行が終わったあと",
     "from": 2,
     "to": 4
    },
    {
     "type": "opt",
     "label": "running なのにループがいない",
     "from": 5,
     "to": 8
    }
   ],
   "messages": [
    {
     "from": "supervisor",
     "to": "files",
     "text": "ロックを取り、book.json がまだあるかを見る",
     "explain": "見回り・Start・Stop・Restart・本を消すことは同じロックで囲む。見回りが一覧を取ったあとに本がごみ箱（books/.trash/）に移されていたら、その本は飛ばす（control.json を書いて、本のフォルダを作り直さないため）。"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "control.json を読む",
     "explain": "desired（running・stopped・idle）、見ているグラフ、fresh、last_spawn、restart。"
    },
    {
     "from": "supervisor",
     "to": "services",
     "text": "waiting_chapters_ready",
     "explain": "実行が終わったあと、素材待ちの章の素材が置かれたか。置かれていれば実行（write）を新しく始める。"
    },
    {
     "from": "supervisor",
     "to": "services",
     "text": "next_graph・has_revision_work",
     "explain": "仕上げた本で、採用した修正項目か振り分け前の候補があり、book.json の auto_revise がオンなら、修正（revise）を新しく始める。"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "最後の修正の実行の状態と開始時刻",
     "explain": "前の修正が失敗していたら、そのあとに採用された項目があるときだけ始める（同じ失敗を繰り返さない）。"
    },
    {
     "from": "supervisor",
     "to": "launcher",
     "text": "child_pid(book)・alive(LOCK の pid)",
     "explain": "自分が起こしたプロセスか、runs/LOCK に書かれたプロセスが生きているか。"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "見ているグラフの最後の実行",
     "explain": "fresh か実行がなければ run、stopped・paused・waiting・running なら（前に起こしてから 60 秒たっていれば）daemon、終わり・失敗なら idle にして結果をメッセージに書く。"
    },
    {
     "from": "supervisor",
     "to": "launcher",
     "text": "spawn(book, run・daemon, graph)",
     "explain": "STOP を消してから起こす。"
    },
    {
     "from": "supervisor",
     "to": "files",
     "text": "control.json：pid・last_spawn・message",
     "explain": "「新しい実行を始めました」「続きから動かしました」「新しいコードで続きから動かしました」など。"
    },
    {
     "from": "supervisor",
     "to": "supervisor",
     "text": "status(book) → BookStatus",
     "kind": "self",
     "explain": "画面に返す状態。動いているループがコードの更新より前に起きたなら code_outdated（新しいコードで続きから、を出す）。"
    }
   ]
  },
  {
   "id": "intake-turn",
   "title": "要件定義の 1 ターン",
   "participants": [
    {
     "id": "screen",
     "label": "画面",
     "kind": "screen"
    },
    {
     "id": "api",
     "label": "routers/intake",
     "kind": "entry"
    },
    {
     "id": "jobs",
     "label": "JobLane（仕事の列）",
     "kind": "entry"
    },
    {
     "id": "intake",
     "label": "IntakeTurnRunner",
     "kind": "application"
    },
    {
     "id": "store",
     "label": "IntakeStore",
     "kind": "adapter"
    },
    {
     "id": "dialog",
     "label": "ClaudeDialog",
     "kind": "adapter"
    },
    {
     "id": "claude",
     "label": "Claude",
     "kind": "external"
    }
   ],
   "frames": [
    {
     "type": "loop",
     "label": "1.2 秒ごと",
     "from": 12,
     "to": 13
    }
   ],
   "messages": [
    {
     "from": "screen",
     "to": "api",
     "text": "POST intake/answer { answers, text }",
     "explain": "選択肢の答えと、自由に書いた文。"
    },
    {
     "from": "api",
     "to": "jobs",
     "text": "busy(book)?",
     "explain": "考え中なら 409「エージェントが考えている途中です」。"
    },
    {
     "from": "api",
     "to": "jobs",
     "text": "start(book, turn)",
     "explain": "前の失敗を消し、asyncio のタスクを作る。"
    },
    {
     "from": "jobs",
     "to": "intake",
     "text": "answer(answers, text)",
     "kind": "async"
    },
    {
     "from": "api",
     "to": "screen",
     "text": "state（busy=true）",
     "kind": "return",
     "explain": "答えを待たずに返す。"
    },
    {
     "from": "intake",
     "to": "store",
     "text": "append(user)・busy の印を置く",
     "explain": "サーバーが落ちて印が残っても、次の起動で消す。"
    },
    {
     "from": "intake",
     "to": "dialog",
     "text": "dialog(prompt, DialogRequest)",
     "explain": "会話・下書き・問題点をプロンプトに。道具は WebSearch・WebFetch と調査のサブエージェント。出力の形は要件定義の 1 ターン。"
    },
    {
     "from": "dialog",
     "to": "claude",
     "text": "1 回のセッション",
     "explain": "ClaudeAgentOptions（permission_mode=dontAsk、設定ファイルを読まない）。"
    },
    {
     "from": "claude",
     "to": "dialog",
     "text": "構造化した出力",
     "kind": "return"
    },
    {
     "from": "dialog",
     "to": "intake",
     "text": "DialogReply",
     "kind": "return"
    },
    {
     "from": "intake",
     "to": "store",
     "text": "save_draft・append(agent)",
     "explain": "下書きに差分を重ね、メッセージ・質問・ready を会話に足す。印を消す。"
    },
    {
     "from": "jobs",
     "to": "jobs",
     "text": "失敗なら errors[book] に理由",
     "kind": "self",
     "explain": "例外はログに残し、画面の error に出す。"
    },
    {
     "from": "screen",
     "to": "api",
     "text": "GET intake",
     "explain": "busy が消えるまで読み直す。"
    },
    {
     "from": "api",
     "to": "screen",
     "text": "会話・下書き・問題点・busy・error",
     "kind": "return"
    }
   ]
  },
  {
   "id": "approve-ledger",
   "title": "台帳の候補を承認し、ずれを修正項目にする",
   "participants": [
    {
     "id": "api",
     "label": "routers/ledger",
     "kind": "entry"
    },
    {
     "id": "usecase",
     "label": "application/ledger",
     "kind": "application"
    },
    {
     "id": "ledger",
     "label": "Ledger",
     "kind": "application"
    },
    {
     "id": "lock",
     "label": "FileStateLock",
     "kind": "adapter"
    },
    {
     "id": "file",
     "label": "LedgerFile",
     "kind": "adapter"
    },
    {
     "id": "revisions",
     "label": "application/revisions",
     "kind": "application"
    },
    {
     "id": "store",
     "label": "Revisions",
     "kind": "application"
    }
   ],
   "frames": [
    {
     "type": "critical",
     "label": "本ごとのロック",
     "from": 2,
     "to": 5
    },
    {
     "type": "critical",
     "label": "本ごとのロック",
     "from": 9,
     "to": 11
    }
   ],
   "messages": [
    {
     "from": "api",
     "to": "usecase",
     "text": "approve_and_import(services, entry, replace)",
     "explain": "画面の「承認」。矛盾する決定を置き換えるなら replace=true。"
    },
    {
     "from": "usecase",
     "to": "ledger",
     "text": "approve(entry, replace)"
    },
    {
     "from": "ledger",
     "to": "lock",
     "text": "hold()",
     "explain": "fcntl.flock（プロセスの間）と RLock（スレッドの間）。同じスレッドなら入れ子にできる。"
    },
    {
     "from": "ledger",
     "to": "file",
     "text": "load()",
     "kind": "call"
    },
    {
     "from": "ledger",
     "to": "ledger",
     "text": "approve_entry（domain の規則）",
     "kind": "self",
     "explain": "候補でなければ LedgerError。決定と矛盾すれば、replace でなければ LedgerError（→ 400）、replace なら矛盾する決定を却下にして承認する。"
    },
    {
     "from": "ledger",
     "to": "file",
     "text": "save()",
     "explain": "一時ファイル（プロセス番号と uuid の名前）から置き換える。"
    },
    {
     "from": "usecase",
     "to": "revisions",
     "text": "import_check_candidates(services)"
    },
    {
     "from": "revisions",
     "to": "revisions",
     "text": "check_candidates：全章の機械の検査",
     "kind": "self",
     "explain": "原稿と参考文献だけで確かめられる検査（ページ・図は書き出さない）。時間がかかるのでロックの外。"
    },
    {
     "from": "revisions",
     "to": "store",
     "text": "locked()",
     "explain": "ここからは、画面とループが同時に取り込んでも二重に足さないよう、1 つのロックで囲む。"
    },
    {
     "from": "revisions",
     "to": "store",
     "text": "decline_stale_checks(見つかったもの)",
     "explain": "もう出てこない誤りの項目（候補・採用）は見送りにする。"
    },
    {
     "from": "revisions",
     "to": "store",
     "text": "add(source=check, …) を新しいものだけ",
     "explain": "はじめから採用。決めごとからのずれは、正しい値と部ごとに 1 件。"
    },
    {
     "from": "store",
     "to": "revisions",
     "text": "足した項目",
     "kind": "return"
    },
    {
     "from": "usecase",
     "to": "api",
     "text": "ledger_view（項目・数・矛盾する決定）",
     "kind": "return"
    }
   ]
  }
 ],
 "stateDiagrams": [
  {
   "id": "lifecycle",
   "title": "本のライフサイクル（Start が始めるグラフ）",
   "description": "application/app.py の next_graph と見回り。要件書を確定したら、計画・実行・仕上げと見回りが続けて動かし、修正のフェーズに入ったら止まる（#41）。仕上げのあとは、実行と仕上げに戻らない。",
   "states": [
    {
     "id": "requirements",
     "label": "要件定義",
     "sub": "グラフの外",
     "x": 0,
     "y": 180
    },
    {
     "id": "plan",
     "label": "計画",
     "sub": "graph plan",
     "x": 270,
     "y": 180
    },
    {
     "id": "write",
     "label": "実行",
     "sub": "graph write",
     "x": 540,
     "y": 180
    },
    {
     "id": "finish",
     "label": "仕上げ",
     "sub": "graph finish",
     "x": 810,
     "y": 180
    },
    {
     "id": "revise",
     "label": "修正",
     "sub": "graph revise",
     "x": 1080,
     "y": 180
    }
   ],
   "start": "requirements",
   "transitions": [
    {
     "from": "requirements",
     "to": "plan",
     "label": "要件書を確定（作る）",
     "actor": "human"
    },
    {
     "from": "plan",
     "to": "write",
     "label": "計画が終わったら続けて",
     "actor": "loop"
    },
    {
     "from": "write",
     "to": "finish",
     "label": "全章を書いたら続けて",
     "actor": "loop"
    },
    {
     "from": "finish",
     "to": "revise",
     "label": "報告を作ったら（人に返さない）",
     "actor": "loop"
    },
    {
     "from": "revise",
     "to": "plan",
     "label": "要件書の新しいバージョン",
     "actor": "human",
     "curve": 90
    },
    {
     "from": "revise",
     "to": "revise",
     "label": "採用した項目があれば見回りが起こす",
     "actor": "loop",
     "loop": "bottom"
    }
   ]
  },
  {
   "id": "chapter",
   "title": "章の状態（write/progress.json）",
   "description": "ChapterStatus。素材待ちは todo のうち、waiting_for が空でないもの（画面の表示だけ）。",
   "states": [
    {
     "id": "todo",
     "label": "todo",
     "sub": "これから（素材待ちを含む）",
     "x": 0,
     "y": 200
    },
    {
     "id": "passed",
     "label": "passed",
     "sub": "合格",
     "x": 620,
     "y": 20
    },
    {
     "id": "needs_human",
     "label": "needs_human",
     "sub": "要確認",
     "x": 620,
     "y": 380
    }
   ],
   "start": "todo",
   "transitions": [
    {
     "from": "todo",
     "to": "passed",
     "label": "関門に合格（record_passed）",
     "actor": "loop"
    },
    {
     "from": "todo",
     "to": "todo",
     "label": "不合格・試行が残る（record_failed）",
     "actor": "loop",
     "loop": "bottom"
    },
    {
     "from": "todo",
     "to": "needs_human",
     "label": "2 試行とも不合格",
     "actor": "loop"
    },
    {
     "from": "passed",
     "to": "todo",
     "label": "設計書の章が変わった",
     "actor": "human"
    },
    {
     "from": "needs_human",
     "to": "todo",
     "label": "設計書の章が変わった",
     "actor": "human"
    }
   ]
  },
  {
   "id": "revision",
   "title": "修正項目の状態（revise/items.json）",
   "description": "人が画面で変えられる移り方は domain/revisions.py の ALLOWED_BY_HUMAN。直し中・直した・要確認は直すループだけが付ける。",
   "states": [
    {
     "id": "candidate",
     "label": "candidate",
     "sub": "候補",
     "x": 0,
     "y": 260
    },
    {
     "id": "accepted",
     "label": "accepted",
     "sub": "採用",
     "x": 340,
     "y": 260
    },
    {
     "id": "fixing",
     "label": "fixing",
     "sub": "直し中",
     "x": 680,
     "y": 260
    },
    {
     "id": "fixed",
     "label": "fixed",
     "sub": "直した",
     "x": 1020,
     "y": 60
    },
    {
     "id": "needs_human",
     "label": "needs_human",
     "sub": "要確認",
     "x": 1020,
     "y": 460
    },
    {
     "id": "declined",
     "label": "declined",
     "sub": "見送り",
     "x": 340,
     "y": 560
    }
   ],
   "start": "candidate",
   "transitions": [
    {
     "from": "candidate",
     "to": "accepted",
     "label": "採用・振り分け役が fix",
     "actor": "both"
    },
    {
     "from": "candidate",
     "to": "declined",
     "label": "見送り・振り分け役が重複",
     "actor": "both"
    },
    {
     "from": "accepted",
     "to": "candidate",
     "label": "候補に戻す",
     "actor": "human"
    },
    {
     "from": "accepted",
     "to": "declined",
     "label": "見送り・機械の誤りが消えた",
     "actor": "both"
    },
    {
     "from": "declined",
     "to": "candidate",
     "label": "候補に戻す",
     "actor": "human"
    },
    {
     "from": "accepted",
     "to": "fixing",
     "label": "直し始める（start_fixing）",
     "actor": "loop"
    },
    {
     "from": "fixing",
     "to": "accepted",
     "label": "試行が残る・途中で終わった",
     "actor": "loop"
    },
    {
     "from": "fixing",
     "to": "fixed",
     "label": "関門に合格",
     "actor": "loop"
    },
    {
     "from": "fixing",
     "to": "needs_human",
     "label": "上限まで直らない",
     "actor": "loop"
    },
    {
     "from": "fixed",
     "to": "accepted",
     "label": "もう一度直す",
     "actor": "human",
     "curve": 30
    },
    {
     "from": "needs_human",
     "to": "accepted",
     "label": "やり直す",
     "actor": "human",
     "curve": -30
    },
    {
     "from": "needs_human",
     "to": "declined",
     "label": "見送り",
     "actor": "human"
    }
   ]
  },
  {
   "id": "ledger",
   "title": "決めごと台帳の項目（write/ledger.json）",
   "description": "計画と章の合格で入るものは、はじめから決定。仕上げと修正から来るものは候補で入り、振り分けか人が決める。機械の検査とすべての役が使うのは決定だけ。",
   "states": [
    {
     "id": "candidate",
     "label": "candidate",
     "sub": "候補",
     "x": 0,
     "y": 220
    },
    {
     "id": "decided",
     "label": "decided",
     "sub": "決定",
     "x": 600,
     "y": 20
    },
    {
     "id": "rejected",
     "label": "rejected",
     "sub": "却下（残す）",
     "x": 600,
     "y": 420
    }
   ],
   "start": "candidate",
   "starts": [
    {
     "to": "decided",
     "label": "計画・章の合格で入る"
    },
    {
     "to": "candidate",
     "label": "仕上げ・修正から入る"
    }
   ],
   "transitions": [
    {
     "from": "candidate",
     "to": "decided",
     "label": "承認・振り分け（多数派に合う）",
     "actor": "both"
    },
    {
     "from": "candidate",
     "to": "rejected",
     "label": "却下・振り分け（重複・少数派）",
     "actor": "both"
    },
    {
     "from": "decided",
     "to": "rejected",
     "label": "矛盾する候補に置き換えて承認",
     "actor": "both",
     "curve": -50
    }
   ]
  },
  {
   "id": "run",
   "title": "実行の状態（runs/<実行>/run.json）",
   "description": "RunStatus。stopped・paused・waiting・running の実行は、見回りが daemon で続きから動かす（RESUMABLE）。",
   "states": [
    {
     "id": "running",
     "label": "running",
     "sub": "動いている",
     "x": 60,
     "y": 240
    },
    {
     "id": "waiting",
     "label": "waiting",
     "sub": "利用枠の待ち",
     "x": 60,
     "y": 0
    },
    {
     "id": "completed",
     "label": "completed",
     "sub": "終わった（end のノード）",
     "x": 640,
     "y": 0
    },
    {
     "id": "failed",
     "label": "failed",
     "sub": "失敗（例外）",
     "x": 640,
     "y": 240
    },
    {
     "id": "stopped",
     "label": "stopped",
     "sub": "止めた（STOP・シグナル）",
     "x": 640,
     "y": 480
    },
    {
     "id": "paused",
     "label": "paused",
     "sub": "一時停止（待ちの上限を決めたとき）",
     "x": 60,
     "y": 480
    }
   ],
   "start": "running",
   "transitions": [
    {
     "from": "running",
     "to": "waiting",
     "label": "RateLimited",
     "actor": "loop"
    },
    {
     "from": "waiting",
     "to": "running",
     "label": "戻る時刻",
     "actor": "loop"
    },
    {
     "from": "running",
     "to": "completed",
     "label": "end に着いた",
     "actor": "loop"
    },
    {
     "from": "running",
     "to": "failed",
     "label": "例外",
     "actor": "loop"
    },
    {
     "from": "running",
     "to": "stopped",
     "label": "STOP",
     "actor": "human"
    },
    {
     "from": "waiting",
     "to": "stopped",
     "label": "待ちの間に STOP",
     "actor": "human",
     "curve": -40
    },
    {
     "from": "running",
     "to": "paused",
     "label": "待ちが上限を超える",
     "actor": "loop"
    },
    {
     "from": "stopped",
     "to": "running",
     "label": "resume（daemon）",
     "actor": "loop"
    },
    {
     "from": "paused",
     "to": "running",
     "label": "resume（daemon）",
     "actor": "loop"
    }
   ]
  },
  {
   "id": "desired",
   "title": "見回りの「動かしたいか」（runs/control.json）",
   "description": "Supervisor が本ごとに持つ desired。画面の Start・Stop と、実行の終わりで変わる。",
   "states": [
    {
     "id": "idle",
     "label": "idle",
     "sub": "何もしない",
     "x": 0,
     "y": 220
    },
    {
     "id": "running",
     "label": "running",
     "sub": "動かしたい",
     "x": 600,
     "y": 20
    },
    {
     "id": "stopped",
     "label": "stopped",
     "sub": "止めたい",
     "x": 600,
     "y": 420
    }
   ],
   "start": "idle",
   "transitions": [
    {
     "from": "idle",
     "to": "running",
     "label": "Start・確定・素材が置かれた・採用した修正項目",
     "actor": "both"
    },
    {
     "from": "running",
     "to": "idle",
     "label": "見ている実行が終わった・失敗した",
     "actor": "loop"
    },
    {
     "from": "running",
     "to": "stopped",
     "label": "Stop",
     "actor": "human"
    },
    {
     "from": "stopped",
     "to": "running",
     "label": "Start",
     "actor": "human"
    },
    {
     "from": "running",
     "to": "running",
     "label": "ループがいなければ起こす",
     "actor": "loop",
     "loop": "right"
    }
   ]
  }
 ]
};
