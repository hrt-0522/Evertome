# コマンド

ふだんは画面だけで足ります。コマンドは、どれも次のフォルダで動かします。

```
cd <道具を clone したフォルダ>
```

| すること | コマンド |
|---|---|
| 画面を開く | `open http://127.0.0.1:8765` |
| サーバーが動いているか見る | `launchctl print gui/$(id -u)/local.evertome.server \| grep -E "state\|pid"` |
| サーバーを起こし直す（道具を更新したあと・おかしいとき） | `launchctl kickstart -k gui/$(id -u)/local.evertome.server` |
| サーバーの登録が外れたとき | `uv run evertome launchd --write` のあと `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.server.plist` |
| ワーカー（要件定義やチャットの返事・公開・控えなどを動かすもの）を起こす | `launchctl kickstart -k gui/$(id -u)/local.evertome.worker`（登録がなければ、`launchd --write` のあと `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/local.evertome.worker.plist`） |
| 道具を更新したあとの依存の入れ直し | `uv sync` |
| ソースに合う画面を受け取って入れる（ふつうはサーバーが起動するときに自分でする） | `uv run evertome web install` |
| 本の一覧 | `uv run evertome books` |
| 次に動かすグラフを、動かす前に検査する | `uv run evertome loop --book books/<本> check` |
| 1 章のページと図を書き出して、機械の検査をする | `uv run evertome chapter --book books/<本> ch01` |
| サーバーを手で動かす（launchd を使わないとき。ワーカーも中で動かす） | `uv run evertome serve --with-worker` |
| ワーカーを手で動かす（launchd を使わないとき） | `uv run evertome worker` |
| ほかの名前（Tailscale の名前など）でも開けるようにする | `uv run evertome serve --allow-host <名前>` |
| 常駐させる設定を書き出す | `uv run evertome launchd --write` |
| 1 冊のループを手で動かす（ふつうは画面のサーバーが起こす） | `uv run evertome loop --book books/<本> run` |
| ループのログを見る | `tail -50 books/<本>/runs/loop.log` |

コマンドの一覧と引数は `uv run evertome --help` と `uv run evertome <コマンド> --help` で見られます。
