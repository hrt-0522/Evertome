"""Google のログインに、Auth0 の開発用の鍵でなく自分の OAuth クライアントを使う（#402）。

開発用の鍵では SSO・多要素認証・prompt=none が正しく働かない（Auth0 の文書）。値が空なら
開発用の鍵になってしまうので、空を許さない。
"""

import re
from pathlib import Path

AUTH0 = Path(__file__).resolve().parents[2] / "infra" / "auth0"
VARIABLES = (AUTH0 / "variables.tf").read_text(encoding="utf-8")


def variable_block(name):
    match = re.search(rf'variable "{name}" \{{\n(.*?)\n\}}', VARIABLES, re.DOTALL)
    assert match, f"variables.tf に {name} がない"
    return match.group(1)


def test_the_google_client_has_no_empty_default():
    for name in ("google_client_id", "google_client_secret"):
        # 既定の値（空）があると、入れ忘れたときに開発用の鍵になる
        assert "default" not in variable_block(name), name


def test_the_google_client_id_must_look_like_a_google_oauth_client():
    block = variable_block("google_client_id")
    assert "validation" in block and ".apps.googleusercontent.com" in block


def test_the_secret_is_marked_sensitive():
    assert "sensitive   = true" in variable_block("google_client_secret")


def test_the_example_tfvars_shows_where_the_google_client_goes():
    example = (AUTH0 / "example.tfvars.txt").read_text(encoding="utf-8")
    assert "google_client_id" in example and "google_client_secret" in example
