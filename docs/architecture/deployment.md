# 配置

この文書は、どこで何が動くかを表す（arc42 7 節）。今の Mac の配置と、ロードマップで決めた EC2 の配置（「これから」）を分けて書く。置き方を変える PR で一緒に直す。なぜそう決めたかは [adr/](../adr/README.md) とロードマップ（[product/roadmap/](../product/roadmap/README.md)）にある。外とのつながりは [context.md](context.md)、道具の更新の手順は運用の手順（#194）で書く。

## 今：本人の Mac 1 台

道具も本も、本人の Mac の中で動く。外に出るのは、Claude への呼び出し、Web の調べ物、GitHub への控えと公開だけ。

```mermaid
flowchart TB
    browser(["ブラウザ<br>http://127.0.0.1:8765"])
    subgraph mac["本人の Mac（macOS）"]
        launchd["launchd<br>local.evertome.server<br>local.evertome.worker"]
        subgraph serverP["画面のサーバー（1 プロセス）"]
            api["FastAPI（/api/v1）と画面の配信"]
            supervisor["見回り（5 秒ごと）"]
        end
        subgraph workerP["ワーカー（1 プロセス）"]
            worker["仕事を列から借りて動かす<br>（要件定義・チャットの返事・公開・控えなど）"]
        end
        queue[("books/.server/queue/<br>仕事の列")]
        subgraph loopP["本ごとのループ（本 1 冊に 1 プロセス、caffeinate の下）"]
            engine["エンジン（graphloop）"]
            subgraph agentLoop["章のループ"]
                writer["作る役<br>（claude の子プロセス）"] --> checker["検査役<br>（claude の子プロセス）"]
                checker -->|"不合格：指摘"| writer
            end
            verifier["コードの検証役<br>（閉じ込め：Seatbelt）"]
            engine --> agentLoop
            checker --> verifier
        end
        books[("books/（本ごと）<br>本のファイル・本ごとの git・runs/")]
        appdata[("アプリのフォルダ<br>login.json（0600）・claude の設定")]
        launchd -->|"いつでも起こし直す"| serverP
        launchd -->|"いつでも起こし直す"| workerP
        api -->|"仕事を積む"| queue
        worker -->|"借りる"| queue
        worker --> books
        browser --> api
        supervisor -->|"起こす・続きから動かす"| loopP
        loopP --> books
        api --> books
        agentLoop -.->|"長期トークン"| appdata
    end
    claude["Claude（Anthropic）"]
    github["GitHub<br>book-名前（控え）・reading-room（公開：Release と望む状態）"]
    pages["Cloudflare Pages"]
    agentLoop --> claude
    books -->|"区切りごとに push"| github
    worker -->|"公開のボタン：GitHub の API で置く・書き換える"| github
    github -->|"push で組み立てる（main・preview）"| pages
```

### 動くもの

| もの | 動き方 | 起こすもの | 落ちたら | コード |
| --- | --- | --- | --- | --- |
| 画面のサーバー | `python -m evertome serve`。`127.0.0.1:8765` だけで待ち受ける。画面（`clients/web/` を作ったもの）も配る。起動するときに、ソースに合うビルドした画面を GitHub の Release `web-builds` から受け取る（ADR 0090） | launchd（`~/Library/LaunchAgents/local.evertome.server.plist`。ログイン時に起動、いつでも起こし直す、間は 60 秒） | launchd が起こし直す。ログは道具のフォルダの `logs/server.out`・`server.err` | `entrypoints/cli.py`、`entrypoints/launchd.py` |
| ワーカー | `python -m evertome worker`。仕事の列（`books/.server/queue/`）から仕事を借りて動かし、結果を本の `jobs/` に書く。API を起こし直しても動いている仕事は止まらない。道具を更新すると、手の空いたときに自分で止まる（ADR 0079） | launchd（`local.evertome.worker`。いつでも起こし直す） | launchd が起こし直す。動いていた仕事は失敗になる（借りる期限 60 秒で、ほかのワーカーが片づける）。ログは `logs/worker.out`・`worker.err` | `entrypoints/worker.py`、`generation/application/jobs.py` |
| 見回り | 画面のサーバーの中で 5 秒ごとに本を見て、動くべき本のループがなければ起こす。終わっていない実行は続きから動かし、フェーズが終われば次のフェーズを始める | 画面のサーバー | サーバーと一緒に起こし直される | `generation/application/supervisor.py` |
| 本ごとのループ | `python -m evertome loop --book <本> run\|daemon --graph <グラフ>`。本 1 冊に 1 プロセス。電源につながっているあいだは `caffeinate -is` の下で動き、Mac を眠らせない | 見回り（`generation/adapters/process/launcher.py`） | 見回りが続きから起こし直す（チェックポイントから）。本人の Stop（STOP のファイル）のときは起こさない。出力は `runs/loop.log` | `generation/application/loops.py`、`workflow/runtime/` |
| エージェント | ループのプロセスから Claude Agent SDK が `claude` を子プロセスで動かす。役ごとに新しいセッション。アプリ専用の設定の置き場所（`CLAUDE_CONFIG_DIR`）と長期トークンを渡す | ループ | 利用枠の上限・ログイン切れは待ってやり直す（[never-stop](../design/never-stop.md)） | `generation/adapters/claude/` |
| コードの検証役 | Claude Code の閉じ込め（Mac は Seatbelt）の中でサンプルコードを動かす。通信先は決めたものだけ | ループ | 閉じ込めが使えなければ、外で動かさずに失敗する | `generation/application/agents.py` |

### 置き場所

| 置き場所 | 中身 | 控え |
| --- | --- | --- |
| 道具のフォルダ（本人の Mac の作業フォルダ） | 道具のコード（GitHub の道具のリポジトリの写し）、`logs/` | GitHub の道具のリポジトリ |
| `books/`（道具のフォルダの中。道具の git では無視） | 1 冊 1 フォルダ（[design/data.md](../design/data.md)）。置き場所は `EVERTOME_BOOKS_DIR` で変えられる | 本ごとの git → GitHub の非公開リポジトリ `book-<名前>`（[ADR 0030](../adr/0030-per-book-git-history.md)）。`runs/` などは控えに入らない |
| `books/.evaluations/` | 採点の記録（本ごとの JSON Lines。追記だけ）と、LLM の採点役のセッションのログ（#346） | なし（採点し直せる。観測の基盤の置き場ができたらそちらへ移す） |
| `books/.config-versions/` | 設定のバージョンの元の JSON（指紋ごとに 1 つ。書き換えない。#512、[ADR 0097](../adr/0097-config-version-fingerprint.md)） | なし（コードと本の設定からいつでも作り直せる） |
| `books/.publish/` | 公開の設定・リリース（`releases/`）・配布の記録 | リリースは Reading Room（`hrt-0522/reading-room`）の GitHub Release、出すものの一覧は reading-room の `environments/*.json`。Cloudflare Pages が reading-room を組み立てる（[ADR 0028](../adr/0028-publish-on-cloudflare-pages.md)・[0066](../adr/0066-split-reading-room-repository.md)・[0106](../adr/0106-publish-through-github-api-to-pages.md)） |
| アプリのフォルダ（`~/Library/Application Support/Evertome`。本人だけが読める） | 長期トークン `login.json`、アプリ専用の claude の設定 | なし（失ったら `claude setup-token` で作り直す。[ADR 0031](../adr/0031-separate-app-login.md)） |

### 道具を新しくするとき

道具のリポジトリの main を手元に取り込み、依存を入れ直し、launchd で画面のサーバーを起こし直す。ループのプロセスは、動き始めたあとにコードが変わっていると画面に「古いコード」と出る。起こし直すと、新しいコードで続きから動く。手順そのものは運用の手順（#194）に書く。

### 今の配置の弱いところ

- 1 台だけ。Mac が眠る（蓋を閉じる）と止まり、復帰したら続きから動く。Mac が壊れると、控えに入らない `runs/`（8 冊で約 4.3GB）は失われる（[design/data.md](../design/data.md)）。
- 画面は `127.0.0.1` だけで、Mac の外からは開けない。
- 画面のサーバーとループのプロセスは同じ本のファイルを書き換えるので、本ごとのロック（fcntl）で守っている。fcntl は macOS と Linux だけで動く（[contracts.md](contracts.md)）。

## これから：EC2

ロードマップの「どこでも動く形にして EC2 に移す」の段で移す。その前に、生成・観測・評価・配布の基盤を分ける（[ADR 0032](../adr/0032-roadmap-split-services.md)、[0037](../adr/0037-otlp-and-contracts-first.md)、[0047](../adr/0047-split-delivery-platform.md)）。

```mermaid
flowchart TB
    person(["本人<br>（Mac・スマホのブラウザ、今後はエージェント経由の MCP）"])
    subgraph tailnet["Tailscale のネットワーク"]
        subgraph ec2["EC2（Linux の仮想マシン。Docker は使わない）"]
            systemd["systemd"]
            subgraph gen["生成の基盤"]
                server["画面のサーバー・/api/v1・/mcp"]
                subgraph loops["本ごとのループ"]
                    w["作る役"] --> c["検査役"]
                    c -->|"不合格：指摘"| w
                    v["コードの検証役<br>（閉じ込め：bubblewrap）"]
                    c --> v
                end
                server --> loops
            end
            evaluations["評価の基盤"]
            collector["OpenTelemetry Collector"]
            telemetry[("観測のファイル<br>（日付ごと）→ DuckDB")]
            books[("books/")]
            systemd --> server
            systemd --> collector
            systemd --> evaluations
            loops --> books
            loops -->|OTLP| collector
            evaluations -->|"成果物を読む API"| server
            evaluations -->|OTLP| collector
            collector --> telemetry
        end
    end
    ssm["AWS Systems Manager<br>Parameter Store（SecureString）"]
    claude["Claude（本番：サブスクリプション）"]
    github["GitHub（控え・公開）"]
    gpu["GPU のインスタンス<br>（使うときだけ立てて消す）"]
    person --> server
    gen -.->|"長期トークン・GitHub のトークンを読む"| ssm
    loops --> claude
    books --> github
    evaluations -.->|"実験の段だけ"| gpu
```

| 項目 | 決めたこと | 決めたところ |
| --- | --- | --- |
| 置き方 | EC2 の仮想マシンに直接置き、systemd で常駐させる。Docker の中では bubblewrap がそのまま動かず、閉じ込めを弱める設定が要るため | ロードマップ 5.1 節 |
| 外から開く | Tailscale のネットワークの中からだけ開く | [ADR 0032](../adr/0032-roadmap-split-services.md)、ロードマップ 6.1 節 |
| 秘密 | サブスクリプションの長期トークンと GitHub のトークンは Parameter Store の SecureString に置き、起動時に読む。Mac はファイルのまま | ロードマップ 5.1 節・6.1 節 |
| Mac 専用の部品 | 内側に約束を置き、adapters に Mac 用と Linux 用を作って、bootstrap で OS を見て選ぶ（launchd → systemd、caffeinate は要らない、通知は Linux では出さない） | ロードマップ 5.1 節 |
| 基盤の置き方 | 4 つの基盤（生成・観測・評価・配布）を分けたまま置く。まず同じマシンの中で、プロセスを分けるのは最後 | [ADR 0037](../adr/0037-otlp-and-contracts-first.md) |
| 入口 | Web 画面は `/api/v1` を通す。今後実装する MCP（`/mcp`、Streamable HTTP）も同じ API を使う | [ADR 0034](../adr/0034-one-typed-api-for-all-entrypoints.md)、[ADR 0108](../adr/0108-web-and-mcp.md)、[design/clients/](../design/clients/README.md) |
| 費用と GPU | EC2 は月 1 万円ほどを目安。GPU はクラウドで使うときだけ立てて消す | [ADR 0040](../adr/0040-separate-experiments-with-api-key.md)、ロードマップ 6.1 節 |

## 未決事項と推奨

| 未決 | 推奨 | 決める時期 |
| --- | --- | --- |
| EC2 での `books/` と観測のファイルの置き場 | EBS のボリュームに置き、日ごとのスナップショットを取る。本は今どおり本ごとの git で GitHub に控える。`runs/` の生ログは圧縮して S3 に移す（消すかは本人に確かめる） | どこでも動く形の段 |
| Mac と EC2 の移る期間 | 同じ本を 2 か所で動かさない。本ごとに Stop → 控えから EC2 に取り込む → EC2 で Start の順で移し、移したことを本の設定に残す | 同じ段 |
| インスタンスの大きさと OS | ループのプロセスは本の数だけ並ぶので、メモリで決める（ループ 1 つと claude の子プロセスの実測を観測で取ってから）。OS は AppArmor が bubblewrap を止めないものを確かめて選ぶ（ロードマップ 5.1 節） | 同じ段の前に実測 |
| 落ちたときの戻し方（マシンごと失ったとき） | スナップショットから戻す手順と、どれだけの時間で戻すかの目標を、運用の手順（#194）と監視の目標（#195）に書く | 同じ段 |
