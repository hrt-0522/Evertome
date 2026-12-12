variable "use_auth0_cli_login" {
  description = "Auth0 CLI（auth0 login）のログインで設定を当てる。false なら AUTH0_CLIENT_ID・AUTH0_CLIENT_SECRET を使う"
  type        = bool
  default     = true
}

variable "api_identifier" {
  description = "API の識別子（アクセストークンの aud）。URL の形だが、つながらなくてよい。あとから変えられない"
  type        = string
  default     = "https://textbook-creator/api/v1"
}

variable "screen_origins" {
  description = "画面を開く場所（BFF の戻り先とログアウト後の行き先に使う）。Tailscale の名前で開くならここに足す"
  type        = list(string)
  default     = ["http://127.0.0.1:8765", "http://localhost:8765"]
}

variable "desktop_callbacks" {
  description = "デスクトップアプリ（Tauri）のログインの戻り先（#154 で決め直す）"
  type        = list(string)
  default     = ["textbook-creator-desktop://callback"]
}

variable "mobile_callbacks" {
  description = "スマホアプリ（Tauri）のログインの戻り先（#155 で決め直す）"
  type        = list(string)
  default     = ["textbook-creator-mobile://callback"]
}

variable "allowed_emails" {
  description = "ログインしてよい人のメールアドレス（Google のアカウント）。個人の情報なので、リポジトリでなく Mac の tfvars に書く"
  type        = list(string)
  sensitive   = true
}

variable "allowed_emails_version" {
  description = "allowed_emails を変えたら 1 つ上げる（値を状態に残さない書き込み専用の秘密なので、変わったことをこれで知らせる）"
  type        = number
  default     = 1
}

variable "google_client_id" {
  description = "Google のログインに使う、自分の Google の OAuth クライアント（Web）の ID。Auth0 の開発用の鍵は使わない（SSO・多要素認証が正しく働かない。#402）"
  type        = string

  validation {
    condition     = endswith(var.google_client_id, ".apps.googleusercontent.com")
    error_message = "Google Cloud で作った OAuth クライアントの ID（〜.apps.googleusercontent.com）を入れる（docs/operations/identity-provider.md）。"
  }
}

variable "google_client_secret" {
  description = "google_client_id の秘密。Mac の tfvars に書き、リポジトリに置かない"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.google_client_secret) > 0
    error_message = "google_client_id の秘密を入れる。"
  }
}
