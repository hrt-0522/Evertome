# 実験専用の Codex 接続

Codex CLI の app-server（Unix ソケットと proxy 対応版）を使う。
アプリと同じ OS ユーザーで、アプリデータディレクトリの codex を
CODEX_HOME に指定する。個人用ディレクトリや API キーは使わない。
サーバー停止中にだけ専用の ChatGPT ログインを行う。以下は Linux の既定パスの例。

```sh
umask 077
export CODEX_HOME="$HOME/.local/share/evertome/codex"
mkdir -p "$CODEX_HOME"
unset OPENAI_API_KEY CODEX_API_KEY
codex login
codex app-server --listen "unix://$CODEX_HOME/server.sock"
```

常駐サーバーは 1 つだけ起動する。ワーカーは認証ファイルを直接扱わず、
同じソケットに排他接続する。期限切れなら停止後に再ログインして起動し直す。
上限時にはループの待機設定に従う。停止後も同じ本を続きから再開する。

Unix ソケットを使えない環境では常駐サーバーを停止し、明示的に
EVERTOME_CODEX_TRANSPORT=stdio を選べる。排他ロック中だけ専用 app-server を
1 プロセス起動する。自動切替はしない。空の専用領域で得られるカタログは
認証の証拠にならないので、ChatGPT 接続を確認できるまで候補を出さない。
