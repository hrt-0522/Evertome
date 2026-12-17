# ID 提供元（Auth0）の手順

この文書は、ログインを任せている ID 提供元（Auth0）の今の用意の仕方・当て方・戻し方を表す。なぜ外に任せるかは [ADR 0044](../adr/0044-sso-with-external-identity-provider.md)、範囲と入口ごとの流れは [design/api.md](../design/api.md) 5 節と [design/clients/](../design/clients/README.md) の 4 節にある。

## 何があるか

下表は Terraform の設定を示す。利用者向け CLI と専用アプリの開発は当面見送る（[ADR 0108](../adr/0108-web-and-mcp.md)）。

設定はコード（Terraform）で持つ：[infra/auth0/](../../infra/auth0/)。画面（Auth0 のダッシュボード）で直接変えない。変えたら次の `apply` で戻る。

| もの | 中身 |
|---|---|
| API（`api.tf`） | 識別子 `https://evertome/api/v1`（トークンの `aud`）、範囲 read・operate・admin、アクセストークン 1 時間、RFC 9068 の形。どのクライアントがどの範囲を求めてよいかは、クライアントごとの許可で決める（許可のないクライアントはトークンを取れない） |
| クライアント（`clients.tf`） | 画面（BFF。秘密を持つ）・CLI（デバイスフロー）・デスクトップ・スマホ（PKCE。秘密なし）・ワーカー（client credentials）。スマホとワーカーは read と operate だけ。リフレッシュトークンは使うたびに入れ替わり、15 日使わないか 30 日で切れる |
| ログインの方法（`login.tf`） | Google のアカウント（`evertome-google`）と、メールとパスワード（テナントに最初からある `Username-Password-Authentication`）。テナント既定の Google（`google-oauth2`）は `evertome-google` と重なるので、このアプリの入口から外す。ログインしてよい人を Action で絞る（どの方法でも、許した人のメールアドレスで、確かめ済みのものだけ。メールとパスワードは、届いた確認メールを開くまで通らない） |
| サーバーの設定（`outputs.tf`） | `server_config`：提供元・API の識別子・クライアント ID・画面とワーカーの秘密 |

MCP のクライアント（Claude Code など）は自分でクライアントを登録しに来る（動的クライアント登録）。その許可は MCP の Issue（#153）で足す。

### 置き場所（Mac）

アプリのデータの場所（`~/Library/Application Support/Evertome/`）に置く。どれも秘密を含むので、リポジトリには置かない（`.gitignore` 済み）。

| ファイル | 中身 | 権限 |
|---|---|---|
| `terraform/auth0.tfstate` | Terraform の状態（クライアントの秘密を含む） | 0600 |
| `auth0.tfvars` | ログインしてよい人のメールアドレスなど（見本は `infra/auth0/example.tfvars.txt`） | 0600 |
| `identity-provider.json` | サーバーが読む設定（`server_config` を書き出したもの）。サーバーは起動のときに読む | 0600 |

## 初めて用意する

人が行うのは 1 と 3 と、Google の OAuth クライアントを作る（下の「Google の OAuth クライアント」）ブラウザの操作だけ。2 と 4 は開発のセッションが Mac で行う。

1. **Auth0 に登録する（人）**：<https://auth0.com/signup> で登録し、テナントを作る。地域はどこでもよい（今のテナントは米国。人の情報を預かる使い方なら日本などを選ぶ。地域はあとから変えられない）。無料の範囲（月 25,000 人まで、機械どうしのトークンは月 1,000 回まで）で足りる。
2. **道具を入れる**：Terraform は `infra/auth0/versions.tf` の `required_version` と同じ版を、署名と照らしてアプリのデータの場所の `bin/` に置く。Homebrew の Terraform は、版が勝手に上がるので使わない。`gpg` がなければ `brew install gnupg` で入れる。

   ```bash
   VERSION=1.17.3
   BIN="$HOME/Library/Application Support/Evertome/bin"
   FILES="terraform_${VERSION}_darwin_arm64.zip terraform_${VERSION}_SHA256SUMS terraform_${VERSION}_SHA256SUMS.sig"
   cd "$(mktemp -d)"
   for file in ${=FILES}; do curl -fsSO "https://releases.hashicorp.com/terraform/$VERSION/$file"; done
   curl -fsS https://www.hashicorp.com/.well-known/pgp-key.txt | gpg --import
   gpg --verify "terraform_${VERSION}_SHA256SUMS.sig" "terraform_${VERSION}_SHA256SUMS"
   grep darwin_arm64 "terraform_${VERSION}_SHA256SUMS" | shasum -a 256 -c -
   ```

   `gpg` が「正しい署名（Good signature）」と出し、主鍵の指紋が `C874 011F 0AB4 0511 0D02  1055 3436 5D94 72D7 468F`（<https://www.hashicorp.com/trust/security> にあるもの）で、`shasum` が `OK` のときだけ、続けて置く。

   ```bash
   unzip "terraform_${VERSION}_darwin_arm64.zip" terraform
   mkdir -p "$BIN" && install -m 755 terraform "$BIN/terraform"
   ```

   Auth0 CLI は `brew install auth0/auth0-cli/auth0` で入れる。Homebrew が Command Line Tools の古さで断るときは、[公式の配布物](https://github.com/auth0/auth0-cli/releases)を同じ版の `checksums.txt` と照らして `bin/` に置く。
3. **Auth0 CLI でログインする（人はブラウザで許可を押すだけ）**：`auth0 login --scopes read:client_keys`。出たコードをブラウザで確かめて許可する。クライアントの秘密を読むのに `read:client_keys` が要る。
4. **当てる**：

   ```bash
   DATA="$HOME/Library/Application Support/Evertome"
   export PATH="$DATA/bin:$PATH"
   mkdir -p "$DATA/terraform" && chmod 700 "$DATA" "$DATA/terraform"
   cd infra/auth0
   export AUTH0_DOMAIN=<テナント>.us.auth0.com  # auth0 tenants list に出るドメイン
   terraform init -backend-config="path=$DATA/terraform/auth0.tfstate"
   terraform plan -var-file="$DATA/auth0.tfvars" -out=plan.out
   terraform apply plan.out && rm plan.out
   (umask 077 && terraform output -json server_config > "$DATA/identity-provider.json")
   chmod 600 "$DATA/terraform/auth0.tfstate"
   launchctl kickstart -k gui/$(id -u)/local.evertome.server
   ```

   新しいテナントに初めて当てるときは、テナントに最初からあるログイン方法の付け替え（`auth0_connection_clients.tenant_default`）が「もうある」と断られる。先に取り込んでから、`plan` と `apply` をやり直す（#295）：

   ```bash
   for name in Username-Password-Authentication google-oauth2; do
     id=$(auth0 api get "connections?name=$name" | jq -r '.[0].id')
     terraform import -var-file="$DATA/auth0.tfvars" "auth0_connection_clients.tenant_default[\"$name\"]" "$id"
   done
   ```

5. **確かめる**：`curl -s http://127.0.0.1:8765/.well-known/oauth-protected-resource` に、提供元（`authorization_servers`）が出る。`identity-provider.json` の `clients.screen.client_secret` が空なら、3 の `--scopes` が足りない。

### Google の OAuth クライアント（人）

Google のログインには、自分の Google の OAuth クライアントを使う。Auth0 の開発用の鍵では SSO・多要素認証・黙ってのログインの確かめ直し（`prompt=none`）が正しく働かないので使わない（[Auth0 の文書](https://auth0.com/docs/authenticate/identity-providers/social-identity-providers/devkeys)。#402）。値がないと `plan` が断る。

1. Google Cloud のコンソールでプロジェクトを作り、「OAuth 同意画面」を作る。User Type は「外部」、承認済みドメインに `auth0.com` を足す。範囲は足さない（email と profile は既定で使える）
2. 「認証情報」→「OAuth クライアント ID を作成」で、種類を「ウェブ アプリケーション」にする。承認済みの JavaScript 生成元に `https://<テナント>.us.auth0.com`、承認済みのリダイレクト URI に `https://<テナント>.us.auth0.com/login/callback` を入れる（[Auth0 の手順](https://developer.auth0.com/resources/labs/authentication/google-social-connection-to-login)）
3. 出たクライアント ID と秘密を、Mac の `auth0.tfvars` の `google_client_id`・`google_client_secret` に書く（見本は `infra/auth0/example.tfvars.txt`）。リポジトリやチャットには貼らない
4. 4 の `plan` と `apply` で当てる。`plan` では `evertome-google` の接続だけが変わる

## 変える

`infra/auth0/` を PR で直し、マージのあと Mac で 4 の `plan` と `apply` を行う。PR の CI（Python のジョブ）が `terraform fmt -check`・`init -backend=false`・`validate` を通すので、書き方の崩れと設定の誤りはマージの前に分かる（状態と資格情報を使う `plan` は CI ではしない。#399）。Terraform やプロバイダーのバージョンを変えたら、CI の `terraform_version` と、ロック（`.terraform.lock.hcl`）の Mac と Linux の両方の印を一緒に直す（`terraform providers lock -platform=darwin_arm64 -platform=linux_amd64`）。`plan` で消える・作り直されるものがあれば、当てる前に確かめる（クライアントを作り直すと ID が変わり、各入口のログインがやり直しになる）。

- Terraform と auth0 プロバイダーの版を上げる：公開日と、その版に侵入などの告知がないかを確かめ、2 の手順で署名と照らしてから `versions.tf` を直し、`terraform init -upgrade` で変わった `.terraform.lock.hcl` も同じ PR に入れる
- ログインしてよい人を変える：`auth0.tfvars` の `allowed_emails` を直し、`allowed_emails_version` を 1 つ上げて当てる（値は状態に残さないので、変わったことを番号で知らせる）
- Tailscale の名前で画面を開く：`auth0.tfvars` の `screen_origins` に足して当てる。サーバーの `--allow-host` にも同じ名前を足す
- 道具の名前を変えた（[ADR 0075](../adr/0075-rename-to-evertome.md)・#448）：クライアント・API・Action の表示名、ログインを断る文、デスクトップとスマホの戻り先（`evertome-desktop://`・`evertome-mobile://`。まだ使うアプリはない）を変えた。クライアントと API は名前だけの書き換えで、ID は変わらない（Action の名前が作り直しになったら、`plan` で付け替え（`auth0_trigger_actions`）も一緒に出るのを確かめる）。当てたあとサーバーの設定（`identity-provider.json`）の書き出しとログインのやり直しは要らない
- API の識別子と Google の接続名を変えた（[ADR 0086](../adr/0086-auth0-identifiers-renamed.md)・#479）：`plan` で、作り直し（`must be replaced`）が API（`auth0_resource_server.api`）と Google の接続（`auth0_connection.google`）の 2 つだけで、そのほかは範囲・クライアントの許可・接続のつなぎ先の作り直しか書き換えなのを確かめてから当てる。クライアント（`auth0_client.*`）が作り直しに出ていたら当てない。当てたら 4 の `terraform output` で `identity-provider.json` を書き出し直し、サーバーを起こし直す。出したトークンは使えなくなるので、画面はログインし直す（CLI のログインはまだ無い。作ったらここに足す。[docs/design/clients/cli.md](../design/clients/cli.md)）
- Google の OAuth クライアントの秘密を入れ替える：Google Cloud で新しい秘密を作り、`auth0.tfvars` の `google_client_secret` を直して当ててから、古い秘密を消す

## 壊れたとき・戻すとき

| 起きたこと | すること |
|---|---|
| トークンが全部 401 になる | `identity-provider.json` の `issuer`・`audience` がテナントと合っているか。サーバーのエラーの記録（`logs/server.err`）を見る。提供元に届かないときも 401 になる |
| ダッシュボードで設定を変えてしまった | `terraform plan` で差を見て `apply` で戻す |
| 当てた変更を戻したい | 前のコミットの `infra/auth0/` で `plan` と `apply` を行う |
| 状態のファイルをなくした | `terraform import` で今のテナントのものを取り込み直す（Terraform の各資源の文書の Import の節）。取り込めないものは、ダッシュボードで消してから `apply` で作り直す |
| 提供元が止まった・使えなくなった | この Mac の上で開いた画面は提供元を通さないので、そのまま使える。外からの入口だけが止まる |
| クライアントの秘密が漏れた | Auth0 のダッシュボードでその秘密を入れ替え（Rotate）、4 の `output` から下をやり直す |
| ログインしてよくない人がログインした | Auth0 のダッシュボードのユーザーから消し、`allowed_emails` を確かめて当て直す |
