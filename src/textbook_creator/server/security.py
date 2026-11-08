"""ほかのサイトからの偽の要求（CSRF）を止める。

画面は 127.0.0.1 で待ち受けるが、ブラウザで開いたほかのサイトが localhost に
POST を送ることはできる。利用枠を使う操作（Start、要件定義の対話、作る）を守るため、
- 送り元（Origin）が自分の画面であること
- 画面に埋めたトークンがヘッダーに付いていること
の両方を確かめる。トークンはサーバーを起動するたびに作り直す。
"""

import secrets

from fastapi import HTTPException, Request

TOKEN_HEADER = "X-Textbook-Token"
# トークンで断ったときの理由（画面が読む）。missing：付いていない、mismatch：今のものと違う
TOKEN_PROBLEM_HEADER = "X-Textbook-Token-Problem"
MISSING_TOKEN = "画面のトークンが付いていません。ページを読み込み直してください"
MISMATCHED_TOKEN = (
    "画面のトークンが、今のサーバーのトークンと違います"
    "（トークンはサーバーを起動するたびに変わります）。ページを読み込み直してください"
)


class RequestGuard:
    def __init__(
        self, port: int, token: str | None = None, extra_hosts: tuple[str, ...] = ()
    ) -> None:
        self.token = token or secrets.token_urlsafe(32)
        # Host ヘッダーも確かめる
        # （DNS リバインディングで、ほかの名前から来る要求を止める）
        self.allowed_hosts = {
            f"{h}:{p}" for h in ("127.0.0.1", "localhost") for p in (port, 5173)
        } | set(extra_hosts)
        # 画面の開発用サーバー（Vite、5173）からの操作も受け付ける
        # （どちらも自分の Mac の中）
        self.allowed_origins = {
            f"http://{host}:{p}" for host in ("127.0.0.1", "localhost") for p in (port, 5173)
        }

    def check_host(self, request: Request) -> bool:
        return request.headers.get("host", "") in self.allowed_hosts

    def check(self, request: Request) -> None:
        origin = request.headers.get("origin")
        if origin is not None and origin not in self.allowed_origins:
            raise HTTPException(403, "ほかのサイトからの操作は受け付けません")
        sent = request.headers.get(TOKEN_HEADER, "")
        if not sent:
            raise HTTPException(403, MISSING_TOKEN, headers={TOKEN_PROBLEM_HEADER: "missing"})
        if not secrets.compare_digest(sent, self.token):
            raise HTTPException(403, MISMATCHED_TOKEN, headers={TOKEN_PROBLEM_HEADER: "mismatch"})
