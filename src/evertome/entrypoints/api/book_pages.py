"""本のページと、掲載コードの実行環境を配るときの決まり（ADR 0123）。

本のページは画面と同じ送り元で開く。動かせるスクリプトは、道具が組み立てたその本の assets/ だけに
し、ページから画面や API へは通信させない。掲載コードを動かす Worker が読めるのは実行環境だけ。
"""

from collections.abc import Callable
from pathlib import PurePosixPath
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, Response

from evertome.entrypoints.api.version import API_PREFIX

LAB_PREFIX = "lab-v1"
# 実行環境の 1 ファイルを、指紋を確かめて返す。一覧にない名前は KeyError、読めなければ ValueError
LabFile = Callable[[str], bytes]
LAB_TYPES = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".wasm": "application/wasm",
    ".json": "application/json",
}
PAGE_POLICY = (
    "default-src 'self'; script-src {assets}; worker-src {assets}; connect-src 'none'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
)
WORKER_POLICY = (
    "default-src 'none'; script-src {assets} {lab} 'wasm-unsafe-eval'; connect-src {lab}; "
    "worker-src 'none'"
)


def site_headers(request: Request, book_id: str, file_path: str) -> dict[str, str]:
    """本のファイル 1 つに付けるヘッダー。Worker の決まりは、その JS の応答のヘッダーで決まる。"""
    host = request.headers["host"]  # 受け付ける名前かは、もう確かめてある（RequestGuard）
    assets = f"{host}{API_PREFIX}/books/{quote(book_id)}/site/assets/"
    script = PurePosixPath(file_path).suffix in (".js", ".mjs")
    policy = WORKER_POLICY if script else PAGE_POLICY
    return {
        "Cache-Control": "no-store",
        "Content-Security-Policy": policy.format(assets=assets, lab=f"{host}/{LAB_PREFIX}/"),
        "X-Content-Type-Options": "nosniff",
    }


def lab_router(lab_file: LabFile) -> APIRouter:
    """掲載コードの実行環境。Reading Room と同じく、サイトの根の /lab-v1/ に置く。"""
    router = APIRouter()

    @router.get(f"/{LAB_PREFIX}/{{name:path}}", include_in_schema=False)
    def listing_runtime(name: str) -> Response:
        try:
            content = lab_file(name)
        except KeyError as error:
            raise HTTPException(404, "ありません") from error
        except (ValueError, OSError) as error:
            raise HTTPException(503, f"掲載コードの実行環境を用意できません：{error}") from error
        return Response(
            content,
            media_type=LAB_TYPES.get(PurePosixPath(name).suffix, "application/octet-stream"),
            headers={
                "Cache-Control": "private, max-age=604800, immutable",
                "X-Content-Type-Options": "nosniff",
            },
        )

    return router


def no_lab_file(name: str) -> bytes:
    """実行環境を渡されていないサーバー（テストなど）では、どの名前もない。"""
    raise KeyError(name)
