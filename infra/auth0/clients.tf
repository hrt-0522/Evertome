# 入口ごとの OAuth クライアント（ADR 0044、docs/design/clients/ の 4 節）。
# 範囲は入口ごとの許可（client grant）で絞る。範囲の割り当ては docs/design/clients/README.md と同じ
locals {
  rotating_refresh_token = {
    rotation_type       = "rotating"
    expiration_type     = "expiring"
    leeway              = 0
    idle_token_lifetime = 1296000 # 15 日使わなければ切れる
    token_lifetime      = 2592000 # 長くても 30 日で切れる
  }

  # 人がログインする入口と、求めてよい範囲
  user_clients = {
    screen  = ["read", "operate", "admin"]
    desktop = ["read", "operate", "admin"]
    cli     = ["read", "operate", "admin"]
    mobile  = ["read", "operate"]
  }
}

# 画面：外から開いた画面のログイン。認可コード＋PKCE をサーバーが行う（BFF、#283）。秘密を持つ
resource "auth0_client" "screen" {
  name                = "Textbook Creator 画面"
  description         = "外から開いた画面のログイン（BFF）。トークンはサーバーが持つ"
  app_type            = "regular_web"
  is_first_party      = true
  oidc_conformant     = true
  grant_types         = ["authorization_code", "refresh_token"]
  callbacks           = [for origin in var.screen_origins : "${origin}/api/v1/session:callback"]
  allowed_logout_urls = [for origin in var.screen_origins : "${origin}/"]

  refresh_token {
    rotation_type       = local.rotating_refresh_token.rotation_type
    expiration_type     = local.rotating_refresh_token.expiration_type
    leeway              = local.rotating_refresh_token.leeway
    idle_token_lifetime = local.rotating_refresh_token.idle_token_lifetime
    token_lifetime      = local.rotating_refresh_token.token_lifetime
  }
}

resource "auth0_client_credentials" "screen" {
  client_id             = auth0_client.screen.id
  authentication_method = "client_secret_post"
}

# CLI：デバイスフロー（RFC 8628）。秘密を持たない
resource "auth0_client" "cli" {
  name            = "Textbook Creator CLI"
  description     = "textbook login（デバイスフロー）"
  app_type        = "native"
  is_first_party  = true
  oidc_conformant = true
  grant_types     = ["urn:ietf:params:oauth:grant-type:device_code", "refresh_token"]

  refresh_token {
    rotation_type       = local.rotating_refresh_token.rotation_type
    expiration_type     = local.rotating_refresh_token.expiration_type
    leeway              = local.rotating_refresh_token.leeway
    idle_token_lifetime = local.rotating_refresh_token.idle_token_lifetime
    token_lifetime      = local.rotating_refresh_token.token_lifetime
  }
}

# デスクトップ・スマホ：認可コード＋PKCE を OS のブラウザで（RFC 8252）。秘密を持たない
resource "auth0_client" "desktop" {
  name            = "Textbook Creator デスクトップ"
  description     = "Tauri のデスクトップアプリ（#154）"
  app_type        = "native"
  is_first_party  = true
  oidc_conformant = true
  grant_types     = ["authorization_code", "refresh_token"]
  callbacks       = var.desktop_callbacks

  refresh_token {
    rotation_type       = local.rotating_refresh_token.rotation_type
    expiration_type     = local.rotating_refresh_token.expiration_type
    leeway              = local.rotating_refresh_token.leeway
    idle_token_lifetime = local.rotating_refresh_token.idle_token_lifetime
    token_lifetime      = local.rotating_refresh_token.token_lifetime
  }
}

resource "auth0_client" "mobile" {
  name            = "Textbook Creator スマホ"
  description     = "Tauri のスマホアプリ（#155）。範囲は read と operate だけ"
  app_type        = "native"
  is_first_party  = true
  oidc_conformant = true
  grant_types     = ["authorization_code", "refresh_token"]
  callbacks       = var.mobile_callbacks

  refresh_token {
    rotation_type       = local.rotating_refresh_token.rotation_type
    expiration_type     = local.rotating_refresh_token.expiration_type
    leeway              = local.rotating_refresh_token.leeway
    idle_token_lifetime = local.rotating_refresh_token.idle_token_lifetime
    token_lifetime      = local.rotating_refresh_token.token_lifetime
  }
}

# public client（秘密を持たない）にする
resource "auth0_client_credentials" "public" {
  for_each = {
    cli     = auth0_client.cli.id
    desktop = auth0_client.desktop.id
    mobile  = auth0_client.mobile.id
  }
  client_id             = each.value
  authentication_method = "none"
}

# 人のいない処理（ワーカーに分けたループ、#270）：client credentials。人のログインが切れても止まらない
resource "auth0_client" "worker" {
  name            = "Textbook Creator ワーカー"
  description     = "人のいない処理（client credentials）"
  app_type        = "non_interactive"
  is_first_party  = true
  oidc_conformant = true
  grant_types     = ["client_credentials"]
}

resource "auth0_client_credentials" "worker" {
  client_id             = auth0_client.worker.id
  authentication_method = "client_secret_post"
}

locals {
  all_client_ids = merge(local.user_client_ids, { worker = auth0_client.worker.id })
  user_client_ids = {
    screen  = auth0_client.screen.id
    desktop = auth0_client.desktop.id
    cli     = auth0_client.cli.id
    mobile  = auth0_client.mobile.id
  }
}

# 人がログインする入口ごとに、求めてよい範囲を許す
resource "auth0_client_grant" "user" {
  for_each     = local.user_clients
  client_id    = local.user_client_ids[each.key]
  audience     = auth0_resource_server.api.identifier
  subject_type = "user"
  scopes       = each.value
  depends_on   = [auth0_resource_server_scopes.api]
}

# ワーカーは read と operate だけ（admin の操作は人が行う）
resource "auth0_client_grant" "worker" {
  client_id    = auth0_client.worker.id
  audience     = auth0_resource_server.api.identifier
  subject_type = "client"
  scopes       = ["read", "operate"]
  depends_on   = [auth0_resource_server_scopes.api]
}
