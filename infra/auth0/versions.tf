# ID 提供元（Auth0）の設定をコードで持つ（#284、ADR 0044）。
# 当て方・戻し方は docs/operations/identity-provider.md。
terraform {
  required_version = "= 1.17.3" # 書き込み専用の値（secrets_wo）には 1.11 以上が要る

  required_providers {
    auth0 = {
      source  = "auth0/auth0"
      version = "= 1.64.0"
    }
  }

  # 状態（state）にはクライアントの秘密が入るので、リポジトリには置かない。
  # 置き場所は init のときに -backend-config="path=..." で渡す（Mac のアプリのデータの場所）。
  # EC2 に移るときは S3 とロックに替える（ロードマップの「どこでも動く形」の段）。
  backend "local" {}
}

# 資格情報は環境変数で渡す（AUTH0_DOMAIN と、Auth0 CLI のログイン。コードに書かない）
provider "auth0" {
  cli_login = var.use_auth0_cli_login
}
