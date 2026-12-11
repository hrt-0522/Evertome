# API（資源サーバー）と範囲。範囲の意味はサーバーの domain/auth.py と docs/design/api.md 5 節に合わせる
locals {
  scopes = {
    read    = "読むだけの操作"
    operate = "本を作る操作と、利用枠を使う操作"
    admin   = "エージェントのログイン・本を消す・公開と公開の設定・控えの先"
  }
}

resource "auth0_resource_server" "api" {
  name        = "Textbook Creator API"
  identifier  = var.api_identifier
  signing_alg = "RS256"

  # アクセストークンは短く（1 時間）。入口はリフレッシュトークンで取り直す
  token_lifetime       = 3600
  allow_offline_access = true
  # 自分のアプリ（first party）には同意の画面を出さない
  skip_consent_for_verifiable_first_party_clients = true
  # RFC 9068 の形の JWT（typ: at+jwt、client_id を持つ）
  token_dialect = "rfc9068_profile"

  # どのクライアントがどの範囲を求めてよいかを、クライアントごとの許可（client grant）で決める。
  # 許可のないクライアントは、この API のトークンを取れない
  subject_type_authorization {
    user {
      policy = "require_client_grant"
    }
    client {
      policy = "require_client_grant"
    }
  }
}

resource "auth0_resource_server_scopes" "api" {
  resource_server_identifier = auth0_resource_server.api.identifier

  dynamic "scopes" {
    for_each = local.scopes
    content {
      name        = scopes.key
      description = scopes.value
    }
  }
}
