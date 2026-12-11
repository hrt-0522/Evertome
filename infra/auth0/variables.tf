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
  description = "Google のログインに使う、自分の Google の OAuth クライアント。空なら Auth0 の開発用の鍵（試すだけの用途）"
  type        = string
  default     = ""
}

variable "google_client_secret" {
  description = "google_client_id の秘密"
  type        = string
  default     = ""
  sensitive   = true
}
