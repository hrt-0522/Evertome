# ログインの方法（Google のアカウント）と、ログインしてよい人を絞る決まり
resource "auth0_connection" "google" {
  name     = "textbook-google"
  strategy = "google-oauth2"

  options {
    # 空なら Auth0 の開発用の鍵。長く使うなら自分の Google の OAuth クライアントを入れる
    client_id     = var.google_client_id
    client_secret = var.google_client_secret
    scopes        = ["email", "profile"]
  }
}

# Google のログインを使ってよい入口（ワーカーは人がいないので入れない）
resource "auth0_connection_clients" "google" {
  connection_id   = auth0_connection.google.id
  enabled_clients = values(local.user_client_ids)
}

# 許した人（メールアドレスを確かめ済み）でなければ、ログインを断る。
# Google のアカウントを持つ人ならだれでもログインできてしまうのを止める
resource "auth0_action" "allow_listed_users" {
  name    = "Textbook Creator：許した人だけ"
  runtime = "node22"
  deploy  = true
  code    = file("${path.module}/actions/allow-listed-users.js")

  supported_triggers {
    id      = "post-login"
    version = "v3"
  }

  # 値は状態（state）に残さない
  secrets_wo {
    name  = "ALLOWED_EMAILS"
    value = join(",", var.allowed_emails)
  }
  secrets_wo_version = var.allowed_emails_version
}

resource "auth0_trigger_actions" "post_login" {
  trigger = "post-login"

  actions {
    id           = auth0_action.allow_listed_users.id
    display_name = auth0_action.allow_listed_users.name
  }
}

# テナントに最初からある方法（メールとパスワード・既定の Google）は「新しい入口にも有効」なので、
# このアプリの入口から外す（#292）。ほかのアプリ（Default App など）の設定は残す
data "auth0_connection" "tenant_default" {
  for_each = toset(["Username-Password-Authentication", "google-oauth2"])
  name     = each.key
}

resource "auth0_connection_clients" "tenant_default" {
  for_each        = data.auth0_connection.tenant_default
  connection_id   = each.value.id
  enabled_clients = setsubtract(each.value.enabled_clients, values(local.all_client_ids))
}
