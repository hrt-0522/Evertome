"""テスト公開・公開・戻すの先を、配布用のサイト Reading Room にする（SitePublisher の実装）。

Reading Room は別のリポジトリ（hrt-0522/reading-room。ADR 0066）。Cloudflare Pages がその
リポジトリを直接見ていて、main への push で本番、preview への push でテスト公開を組み立てる
（reading-room の ADR 0003、Evertome の ADR 0106）。
Evertome は GitHub の API だけで、次の順に動かす（#417）：

1. reading-room に Release（タグ release-<release_id の頭 12 文字>）を作り、<release_id>.tar を
   添付する。あれば置き直さない（大きさが違えば上げ直す）
2. main の environments/staging.json（テスト公開）か production.json（公開）の、その本の行だけを
   書き換えてコミットする。同じなら何もしない。書く直前にほかのコミットが入ったら読み直す
3. テスト公開なら、preview のブランチを main のそのコミットに進める（いつも早送りだけ）

Mac の手元の写しも、組み立ても使わない。組み立てるのは Pages。鍵は Mac の gh のログイン
（gh auth token）か EVERTOME_GITHUB_TOKEN。1 で失敗したら望む状態は元のまま。
"""

import base64
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NoReturn

from evertome.common.file_lock import FileStateLock
from evertome.common.files import read_json, write_json_atomic
from evertome.common.timing import StepTimer
from evertome.contracts.delivery import ReleaseManifest
from evertome.delivery.domain.publishing import (
    PublishCommit,
    PublishFailedError,
    PublishSettings,
    PublishTarget,
)

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"
# 公開の先と、Reading Room の望む状態のファイルの名前
ENVIRONMENTS: dict[PublishTarget, str] = {
    PublishTarget.PREVIEW: "staging",
    PublishTarget.PRODUCTION: "production",
}
MAIN_BRANCH = "main"
PREVIEW_BRANCH = "preview"
# リリースは数十 MB になることがある
HTTP_TIMEOUT_SECONDS = 600
# 書く直前にほかのコミットが入ったとき、読み直す回数
COMMIT_ATTEMPTS = 3

GITHUB_NAME = r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?"
REPOSITORY = re.compile(rf"^({GITHUB_NAME})/({GITHUB_NAME})$")
GITHUB_PREFIXES = ("https://github.com/", "git@github.com:")


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.body or b"{}")
        except json.JSONDecodeError:
            return {}


# (method, url, headers, body) -> 答え
HttpRequest = Callable[[str, str, dict[str, str], bytes | None], HttpResponse]


def http_request(
    method: str, url: str, headers: dict[str, str], body: bytes | None
) -> HttpResponse:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            return HttpResponse(response.status, response.read(), dict(response.headers))
    except urllib.error.HTTPError as error:
        return HttpResponse(error.code, error.read(), dict(error.headers or {}))
    except (urllib.error.URLError, TimeoutError) as error:
        raise PublishFailedError(f"GitHub につながりませんでした：{error}") from error


def gh_auth_token() -> str:
    """Mac の gh のログインの鍵。EVERTOME_GITHUB_TOKEN があればそちら。"""
    configured = os.environ.get("EVERTOME_GITHUB_TOKEN", "").strip()
    if configured:
        return configured
    try:
        completed = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, text=True, timeout=30
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise PublishFailedError(
            "GitHub の鍵がありません。gh を入れて gh auth login してください"
        ) from error
    token = completed.stdout.strip()
    if completed.returncode != 0 or not token:
        raise PublishFailedError("GitHub の鍵がありません。gh auth login してください")
    return token


def repository_name(written: str) -> str:
    """公開の設定の「リポジトリ」を owner/name にする（GitHub のリポジトリだけ）。"""
    name = written.strip()
    for prefix in GITHUB_PREFIXES:
        name = name.removeprefix(prefix)
    name = name.rstrip("/").removesuffix(".git")
    if REPOSITORY.match(name):
        return name
    raise PublishFailedError(
        f"公開用リポジトリ「{written}」は GitHub のリポジトリではありません"
        "（https://github.com/hrt-0522/reading-room のように書いてください）"
    )


def release_tag(release_id: str) -> str:
    return f"release-{release_id[:12]}"


class ReadingRoomPublisher:
    def __init__(
        self,
        root: Path,
        *,
        token: Callable[[], str] | None = None,
        http: HttpRequest | None = None,
    ) -> None:
        self.root = root
        self.settings_path = root / "settings.json"
        self.token_source = token
        self.http = http
        self.lock = FileStateLock.for_path(root / ".lock")

    # ---- 設定 ----------------------------------------------------------------

    def settings(self) -> PublishSettings:
        data = read_json(self.settings_path) or {}
        return PublishSettings(repo_url=data.get("repo_url", ""), site_url=data.get("site_url", ""))

    def save_settings(self, settings: PublishSettings) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        write_json_atomic(self.settings_path, settings.to_json())

    # ---- 出す ----------------------------------------------------------------

    def publish(
        self,
        package: Path,
        manifest: ReleaseManifest,
        target: PublishTarget,
        *,
        timer: StepTimer | None = None,
    ) -> PublishCommit:
        repo_url = self.settings().repo_url
        if not repo_url:
            raise PublishFailedError("公開用リポジトリの URL が設定されていません")
        repository = repository_name(repo_url)
        timer = timer or StepTimer()
        self.root.mkdir(parents=True, exist_ok=True)
        # 渡されなければ、そのときのモジュールの口を使う（テストが差し替えられる）
        token = (self.token_source or gh_auth_token)()
        github = GitHubSession(repository, token, self.http or http_request)
        environment = ENVIRONMENTS[target]
        with self.lock.hold():
            with timer.step("リリースを GitHub に置く"):
                github.ensure_release_asset(package, manifest)
            with timer.step("望む状態を書き換える"):
                changed, commit = github.set_book_release(
                    environment, manifest.book.slug, manifest.release_id
                )
            if target is PublishTarget.PREVIEW:
                with timer.step("テスト公開のブランチを進める"):
                    github.move_branch(PREVIEW_BRANCH, commit)
        return PublishCommit(changed=changed, commit=commit)


class GitHubSession:
    """1 回の公開のあいだ、1 つのリポジトリに GitHub の REST API で話しかける。"""

    def __init__(self, repository: str, token: str, http: HttpRequest) -> None:
        self.repository = repository
        self.token = token
        self.http = http

    def call(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        *,
        base: str = API,
        body: bytes | None = None,
        content_type: str = "application/json",
        allow: tuple[int, ...] = (),
    ) -> HttpResponse:
        if payload is not None:
            body = json.dumps(payload).encode()
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "evertome",
        }
        if body is not None:
            headers["Content-Type"] = content_type
        response = self.http(method, f"{base}/repos/{self.repository}{path}", headers, body)
        if response.status < 300 or response.status in allow:
            return response
        self._raise_failure(method, path, response)

    def _raise_failure(self, method: str, path: str, response: HttpResponse) -> NoReturn:
        """許していない GitHub の応答を、元の状態とメッセージを保って知らせる。"""
        message = response.json().get("message", "") if isinstance(response.json(), dict) else ""
        hint = ""
        if response.status in (401, 403):
            hint = "。GitHub の鍵を確かめてください（Mac なら gh auth login）"
        raise PublishFailedError(
            f"GitHub の {method} {path.split('?')[0]} が {response.status} で断られました"
            f"（{message}）{hint}"
        )

    # ---- 1. リリース -----------------------------------------------------------

    def ensure_release_asset(self, package: Path, manifest: ReleaseManifest) -> None:
        tag = release_tag(manifest.release_id)
        release = self.release(tag)
        if release is None:
            created = self.call(
                "POST",
                "/releases",
                {
                    "tag_name": tag,
                    "target_commitish": MAIN_BRANCH,
                    "name": f"{manifest.book.slug} {manifest.release_id[:12]}",
                    "body": f"{manifest.book.title}（本のバージョン {manifest.book.git_version}）",
                    "make_latest": "false",
                },
                allow=(422,),
            )
            # 同時に作られていたら（422）、読み直す
            release = created.json() if created.status < 300 else self.release(tag)
            if release is None:
                raise PublishFailedError(f"GitHub の Release {tag} を作れませんでした")
        name = f"{manifest.release_id}.tar"
        size = package.stat().st_size
        for asset in release.get("assets", []):
            if asset.get("name") != name:
                continue
            if asset.get("state") == "uploaded" and asset.get("size") == size:
                return
            self.call("DELETE", f"/releases/assets/{asset['id']}")
        query = urllib.parse.urlencode({"name": name})
        self.call(
            "POST",
            f"/releases/{release['id']}/assets?{query}",
            base=UPLOADS,
            body=package.read_bytes(),
            content_type="application/x-tar",
        )

    def release(self, tag: str) -> dict[str, Any] | None:
        response = self.call("GET", f"/releases/tags/{tag}", allow=(404,))
        return None if response.status == 404 else response.json()

    # ---- 2. 望む状態 -----------------------------------------------------------

    def set_book_release(self, environment: str, slug: str, release_id: str) -> tuple[bool, str]:
        """望む状態のその本の行を書き換える。(変わったか, main の今のコミット)。"""
        path = f"/contents/environments/{environment}.json"
        for _ in range(COMMIT_ATTEMPTS):
            current_response = self.call("GET", f"{path}?ref={MAIN_BRANCH}", allow=(404,))
            current = current_response.json()
            text = base64.b64decode(current.get("content", "")).decode("utf-8")
            content = json.loads(text) if text.strip() else {"schema_version": "1", "books": {}}
            books = {**content.get("books", {}), slug: {"release_id": release_id}}
            content["books"] = dict(sorted(books.items()))
            updated = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
            if updated == text:
                return False, self.branch_head(MAIN_BRANCH) or ""
            payload = {
                "message": f"{environment}: {slug} を {release_id[:12]} にする",
                "content": base64.b64encode(updated.encode("utf-8")).decode("ascii"),
                "branch": MAIN_BRANCH,
            }
            if current_response.status != 404:
                payload["sha"] = current.get("sha")
            response = self.call(
                "PUT",
                path,
                payload,
                # 404 のあとに別の公開が先にファイルを作ると、GitHub は 422 を返す。
                allow=(409, 422) if current_response.status == 404 else (409,),
            )
            if response.status == 422:
                # 422 は入力エラーにも使われる。再取得で別の公開による作成を確認できた
                # ときだけ競合とみなし、まだ 404 なら元の 422 をそのまま知らせる。
                created_elsewhere = self.call("GET", f"{path}?ref={MAIN_BRANCH}", allow=(404,))
                if created_elsewhere.status == 404:
                    self._raise_failure("PUT", path, response)
            elif response.status != 409:
                return True, response.json()["commit"]["sha"]
        raise PublishFailedError(
            f"environments/{environment}.json を書く間にほかの変更が続きました。"
            "もう一度試してください"
        )

    # ---- 3. ブランチ -----------------------------------------------------------

    def branch_head(self, branch: str) -> str | None:
        response = self.call("GET", f"/git/ref/heads/{branch}", allow=(404,))
        return None if response.status == 404 else response.json()["object"]["sha"]

    def move_branch(self, branch: str, commit: str) -> None:
        """branch を commit に早送りする（なければ作る）。"""
        if self.branch_head(branch) is None:
            self.call("POST", "/git/refs", {"ref": f"refs/heads/{branch}", "sha": commit})
            return
        self.call("PATCH", f"/git/refs/heads/{branch}", {"sha": commit, "force": False})
