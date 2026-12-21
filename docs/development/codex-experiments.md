# 実験用の公式 SDK と専用ログイン

依存は `uv sync --locked` で入れる。Codex の実行環境は OpenAI の Python SDK が選び、
排他ロックを取っている間だけ起動する。常駐プロセスや接続先の指定は要らない。

## 旧常駐サーバーから移る

1. 実行中の本を区切りまで進め、Evertome のワーカーを停止する。専用の常駐サーバーの自動再起動を止め、そのサーバーを停止する。個人用の Codex は対象外。
2. アプリのデータ置き場の `codex/server.sock` を確認する。残っている間、アプリは SDK を起動しない。所有者と場所を確かめ、旧プロセスが終了し、ソケットが使われていないと確認できた場合だけ、残ったソケットを片付ける。認証ファイルや `session.lock` は消さない。
3. 旧設定の `EVERTOME_CODEX_TRANSPORT` は使わない。常駐サーバーを再起動せず、下の専用ログインを確認して Evertome を起動する。実験のモデル一覧を再取得し、同じ本を再開する。

## Codex のログイン

アプリと同じ OS ユーザーで、アプリ停止中に人が公式のログイン操作を行う。
既に専用のファイルに有効な ChatGPT ログインがあればやり直す必要はない。
下は Linux の既定の置き場の例。macOS は `~/Library/Application Support/Evertome/codex`、
`EVERTOME_APP_DATA_DIR` を設定した場合はその下の `codex` を使う。個人の設定をコピーしない。

```sh
(
  umask 077
  export CODEX_HOME="$HOME/.local/share/evertome/codex"
  mkdir -p "$CODEX_HOME"
  unset OPENAI_API_KEY CODEX_API_KEY
  codex -c 'cli_auth_credentials_store="file"' login
)
```

空の領域でも一覧が返ることがある。SDK のアカウント確認で ChatGPT と分かったときだけ
候補を表示し、実行する。認証が切れたら再ログインする。上限時は本の待機設定に従う。
接続失敗時に個人の設定や API キー、別のモデルには切り替えない。

## Claude のログイン

「アプリのログイン」に登録した専用の OAuth トークンを使う。生成は Claude Agent SDK、
一覧は Anthropic Python SDK の `models.list` で取得する。接続先は Anthropic に固定する。
`ANTHROPIC_CUSTOM_HEADERS` があると一覧の取得を止めるので、アプリの起動環境から外す。
一覧の取得権限がない場合も API キーや試しの推論は使わない。
