"""提供元のアクセストークン（JWT）の確かめ（adapters/auth/oidc.py。#151、ADR 0044）。

テスト用の署名の鍵で JWT を作り、JWKS と discovery は偽の fetch で渡す（外に出ない）。
"""

import json
import time

import pytest
from joserfc import jwt
from joserfc.jwk import KeySet, OctKey, RSAKey

from evertome.generation.adapters.auth import oidc
from evertome.generation.adapters.auth.oidc import NoTokenVerifier, OidcTokenVerifier, make_verifier
from evertome.generation.domain.auth import InvalidTokenError

ISSUER = "https://idp.test/"
AUDIENCE = "https://textbook.test/api/v1"
KEY = RSAKey.generate_key(2048, parameters={"kid": "k1"}, private=True)
OTHER_KEY = RSAKey.generate_key(2048, parameters={"kid": "k2"}, private=True)


def sign(key=KEY, alg="RS256", **overrides) -> str:
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "auth0|someone",
        "azp": "cli-client",
        "iat": now,
        "exp": now + 300,
        "scope": "read operate",
    }
    claims.update(overrides)
    claims = {name: value for name, value in claims.items() if value is not None}
    return jwt.encode({"alg": alg, "kid": key.kid}, claims, key)


class FakeProvider:
    """discovery と JWKS を返す偽の提供元。何回取りに来たかを数える。"""

    def __init__(self, *keys):
        self.keys = list(keys)
        self.requests: list[str] = []

    def __call__(self, url: str) -> dict:
        self.requests.append(url)
        if url.endswith("/.well-known/openid-configuration"):
            return {"issuer": ISSUER, "jwks_uri": "https://idp.test/jwks.json"}
        assert url == "https://idp.test/jwks.json"
        return KeySet(self.keys).as_dict(private=False)


def verifier(provider: FakeProvider) -> OidcTokenVerifier:
    return OidcTokenVerifier(ISSUER, AUDIENCE, fetch=provider)


def test_a_good_token_becomes_a_principal_with_its_scopes():
    provider = FakeProvider(KEY)
    principal = verifier(provider).verify(sign())
    assert principal.subject == "auth0|someone"
    assert principal.client_id == "cli-client"
    assert principal.kind == "token"
    assert principal.allows("operate") and not principal.allows("admin")
    # 鍵の場所は discovery から引き、2 回目からは取りに行かない
    assert provider.requests == [
        f"{ISSUER}.well-known/openid-configuration",
        "https://idp.test/jwks.json",
    ]
    verifier_with_cache = verifier(provider)
    verifier_with_cache.verify(sign())
    verifier_with_cache.verify(sign())
    assert len(provider.requests) == 4


def test_auth0_permissions_count_as_scopes_and_client_id_works_without_azp():
    principal = verifier(FakeProvider(KEY)).verify(
        sign(scope=None, azp=None, client_id="m2m", permissions=["read", "admin", "unknown"])
    )
    assert principal.client_id == "m2m"
    assert (
        principal.allows("admin") and principal.allows("read") and not principal.allows("operate")
    )


# 時刻の例は「今からのずれ（秒）」で書き、テストを動かすときに今の時刻を足す（#386）。
# 集めたときに時刻を決めると、集めてから 2 分より長くたって動いたとき、「まだ使えない」が過去になる
NOW_RELATIVE = ("exp", "nbf")


@pytest.mark.parametrize(
    ("overrides", "why"),
    [
        ({"iss": "https://evil.test/"}, "発行元が違う"),
        ({"aud": "https://other.test/api"}, "宛先が違う"),
        ({"exp": -120}, "期限切れ（許すずれ 30 秒より前）"),
        ({"nbf": 120}, "まだ使えない"),
        ({"exp": None}, "期限がない"),
        ({"sub": None}, "だれのものかがない"),
    ],
)
def test_tokens_with_wrong_claims_are_refused(overrides, why):
    now = int(time.time())
    claims = {
        name: now + value if name in NOW_RELATIVE and value is not None else value
        for name, value in overrides.items()
    }
    with pytest.raises(InvalidTokenError):
        verifier(FakeProvider(KEY)).verify(sign(**claims))


def test_small_clock_skew_is_allowed():
    verifier(FakeProvider(KEY)).verify(sign(exp=int(time.time()) - 10))


def test_a_token_signed_by_someone_else_is_refused():
    forged = sign(key=RSAKey.generate_key(2048, parameters={"kid": "k1"}, private=True))
    with pytest.raises(InvalidTokenError):
        verifier(FakeProvider(KEY)).verify(forged)


def test_symmetric_and_unsigned_algorithms_are_refused():
    secret = OctKey.generate_key(256, parameters={"kid": "k1"})
    with pytest.raises(InvalidTokenError):
        verifier(FakeProvider(KEY)).verify(sign(key=secret, alg="HS256"))
    header, payload, _ = sign().split(".")
    with pytest.raises(InvalidTokenError):
        verifier(FakeProvider(KEY)).verify(f"{header}.{payload}.")
    with pytest.raises(InvalidTokenError):
        verifier(FakeProvider(KEY)).verify("not-a-jwt")


def test_a_rotated_key_is_fetched_again_but_not_more_than_once_a_minute(monkeypatch):
    provider = FakeProvider(KEY)
    checker = verifier(provider)
    clock = [1000.0]
    monkeypatch.setattr(oidc.time, "monotonic", lambda: clock[0])
    checker.verify(sign())
    provider.keys = [KEY, OTHER_KEY]  # 提供元が新しい鍵を足した
    clock[0] += 61
    assert checker.verify(sign(key=OTHER_KEY)).subject == "auth0|someone"
    fetched = len(provider.requests)
    # 知らない鍵 ID が続けて来ても、1 分のうちは取り直さない（提供元を叩かせない）
    unknown = RSAKey.generate_key(2048, parameters={"kid": "k9"}, private=True)
    for _ in range(3):
        with pytest.raises(InvalidTokenError):
            checker.verify(sign(key=unknown))
    assert len(provider.requests) == fetched


def test_an_unreachable_provider_refuses_the_token():
    def unreachable(url):
        raise OSError("connection refused")

    with pytest.raises(InvalidTokenError, match="公開鍵を取れませんでした"):
        OidcTokenVerifier(ISSUER, AUDIENCE, fetch=unreachable).verify(sign())


def test_metadata_names_the_provider_and_scopes():
    assert verifier(FakeProvider(KEY)).metadata() == {
        "authorization_servers": [ISSUER],
        "scopes_supported": ["read", "operate", "admin"],
    }


def test_without_a_provider_every_token_is_refused(tmp_path):
    missing = tmp_path / "identity-provider.json"
    assert isinstance(make_verifier({}, missing), NoTokenVerifier)
    assert isinstance(make_verifier({"EVERTOME_OIDC_ISSUER": ISSUER}, missing), NoTokenVerifier)
    with pytest.raises(InvalidTokenError):
        NoTokenVerifier().verify(sign())


def test_the_provider_comes_from_the_config_file_and_the_environment_wins(tmp_path):
    config = tmp_path / "identity-provider.json"
    config.write_text(
        json.dumps(
            {"issuer": ISSUER, "audience": AUDIENCE, "clients": {"cli": {"client_id": "c"}}}
        ),
        encoding="utf-8",
    )
    from_file = make_verifier({}, config)
    assert isinstance(from_file, OidcTokenVerifier)
    assert (from_file.issuer, from_file.audience, from_file.jwks_url) == (ISSUER, AUDIENCE, "")
    environ = {
        "EVERTOME_OIDC_ISSUER": "https://other.test/",
        "EVERTOME_OIDC_JWKS_URL": "https://x/j",
    }
    overridden = make_verifier(environ, config)
    assert isinstance(overridden, OidcTokenVerifier)
    assert (overridden.issuer, overridden.audience) == ("https://other.test/", AUDIENCE)
    assert overridden.jwks_url == "https://x/j"


def test_a_broken_config_file_stops_the_server_instead_of_dropping_the_guard(tmp_path):
    config = tmp_path / "identity-provider.json"
    config.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="形が違います"):
        make_verifier({}, config)
    config.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        make_verifier({}, config)
