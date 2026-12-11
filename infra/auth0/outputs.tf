# サーバーが読む設定（docs/operations/identity-provider.md の手順で
# アプリのデータの場所の identity-provider.json に書き出す。秘密を含むので 0600）
output "server_config" {
  sensitive = true
  value = {
    issuer   = "https://${data.auth0_tenant.current.domain}/"
    audience = auth0_resource_server.api.identifier
    clients = {
      screen = {
        client_id     = auth0_client.screen.id
        client_secret = auth0_client_credentials.screen.client_secret
      }
      cli     = { client_id = auth0_client.cli.id }
      desktop = { client_id = auth0_client.desktop.id }
      mobile  = { client_id = auth0_client.mobile.id }
      worker = {
        client_id     = auth0_client.worker.id
        client_secret = auth0_client_credentials.worker.client_secret
      }
    }
  }
}

data "auth0_tenant" "current" {}
