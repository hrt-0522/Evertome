"""テストで使う、GitHub の reading-room の作り物（#417）。

公開は GitHub の API だけで行う（reading-room の ADR 0003）。テストでは本物の GitHub に
つながず、この作り物が、使う道の分だけ API のふりをする：

- Release：タグで探す・作る・添付を上げる・添付を消す
- ファイルの中身（contents）：読む・書いてコミットする
- ブランチの参照（git/refs）：読む・進める・作る

ブランチはコミットの列で持ち、コミットはそのときの全部のファイル（道 → 中身）を持つ。
"""

import base64
import hashlib
import json
from dataclasses import dataclass, field
from urllib.parse import parse_qs, urlsplit

from evertome.delivery.adapters.reading_room import HttpResponse

EMPTY_ENVIRONMENT = '{\n  "schema_version": "1",\n  "books": {}\n}\n'


@dataclass
class FakeRelease:
    id: int
    tag: str
    name: str
    assets: dict[str, bytes] = field(default_factory=dict)
    asset_ids: dict[str, int] = field(default_factory=dict)


class FakeGitHub:
    """reading-room の作り物。呼ばれた (method, 道) を calls に覚える。"""

    def __init__(self, repository: str = "hrt-0522/reading-room") -> None:
        self.repository = repository
        self.commits: dict[str, dict[str, str]] = {}
        self.messages: dict[str, str] = {}
        self.parents: dict[str, str] = {}
        self.refs: dict[str, str] = {}
        self.releases: dict[str, FakeRelease] = {}
        self.calls: list[tuple[str, str]] = []
        self.failures: list[tuple[str, str, int]] = []
        self.tokens: list[str] = []
        self._next_id = 1
        start = self.commit(
            {
                "environments/staging.json": EMPTY_ENVIRONMENT,
                "environments/production.json": EMPTY_ENVIRONMENT,
            },
            "始める",
        )
        self.refs["main"] = start

    # ---- テストから見る ----------------------------------------------------------

    def books(self, branch: str, environment: str) -> dict:
        files = self.commits[self.refs[branch]]
        return json.loads(files[f"environments/{environment}.json"])["books"]

    def head_message(self, branch: str = "main") -> str:
        return self.messages[self.refs[branch]]

    def asset(self, tag: str, name: str) -> bytes | None:
        release = self.releases.get(tag)
        return release.assets.get(name) if release else None

    def fail(self, method: str, path_part: str, status: int) -> None:
        """次に method で path_part を含む道を呼ばれたら、status で断る（1 回だけ）。"""
        self.failures.append((method, path_part, status))

    def push_elsewhere(self, path: str, text: str) -> str:
        """ほかの人が main にコミットした（殻を直したなど）。"""
        head = self.refs["main"]
        sha = self.commit({**self.commits[head], path: text}, "ほかの直し")
        self.parents[sha] = head
        self.refs["main"] = sha
        return sha

    # ---- 作り物の中 ------------------------------------------------------------

    def commit(self, files: dict[str, str], message: str) -> str:
        sha = hashlib.sha1(
            (json.dumps(files, sort_keys=True) + message + str(len(self.commits))).encode()
        ).hexdigest()
        self.commits[sha] = dict(files)
        self.messages[sha] = message
        return sha

    def new_id(self) -> int:
        self._next_id += 1
        return self._next_id

    def __call__(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> HttpResponse:
        parts = urlsplit(url)
        path = parts.path
        self.calls.append((method, path))
        self.tokens.append(headers.get("Authorization", ""))
        for index, (fail_method, part, status) in enumerate(self.failures):
            if fail_method == method and part in path:
                del self.failures[index]
                return answer(status, {"message": "作り物が断りました"})
        prefix = f"/repos/{self.repository}"
        if not path.startswith(prefix):
            return answer(404, {"message": "Not Found"})
        rest = path[len(prefix) :]
        query = {key: values[0] for key, values in parse_qs(parts.query).items()}
        data = (
            json.loads(body) if body and headers.get("Content-Type") == "application/json" else {}
        )
        if parts.netloc == "uploads.github.com":
            return self.upload(rest, query, body or b"")
        if method == "GET" and rest.startswith("/releases/tags/"):
            release = self.releases.get(rest.removeprefix("/releases/tags/"))
            return answer(200, release_json(release)) if release else answer(404, {})
        if method == "POST" and rest == "/releases":
            if data["tag_name"] in self.releases:
                return answer(422, {"message": "already_exists"})
            release = FakeRelease(self.new_id(), data["tag_name"], data.get("name", ""))
            self.releases[release.tag] = release
            return answer(201, release_json(release))
        if method == "DELETE" and rest.startswith("/releases/assets/"):
            asset_id = int(rest.rsplit("/", 1)[1])
            for release in self.releases.values():
                for name, known in list(release.asset_ids.items()):
                    if known == asset_id:
                        del release.asset_ids[name]
                        del release.assets[name]
                        return answer(204, {})
            return answer(404, {})
        if rest.startswith("/contents/"):
            return self.contents(method, rest.removeprefix("/contents/"), query, data)
        if rest.startswith("/git/ref/heads/") and method == "GET":
            branch = rest.removeprefix("/git/ref/heads/")
            if branch not in self.refs:
                return answer(404, {})
            return answer(200, {"object": {"sha": self.refs[branch]}})
        if rest.startswith("/git/refs/heads/") and method == "PATCH":
            branch = rest.removeprefix("/git/refs/heads/")
            if branch not in self.refs:
                return answer(422, {"message": "Reference does not exist"})
            if not data.get("force") and not self.is_ancestor(self.refs[branch], data["sha"]):
                return answer(422, {"message": "Update is not a fast forward"})
            self.refs[branch] = data["sha"]
            return answer(200, {"object": {"sha": data["sha"]}})
        if rest == "/git/refs" and method == "POST":
            branch = data["ref"].removeprefix("refs/heads/")
            if branch in self.refs:
                return answer(422, {"message": "Reference already exists"})
            self.refs[branch] = data["sha"]
            return answer(201, {"object": {"sha": data["sha"]}})
        return answer(404, {"message": f"作り物が知らない道：{method} {path}"})

    def upload(self, rest: str, query: dict[str, str], body: bytes) -> HttpResponse:
        release_id = int(rest.removeprefix("/releases/").split("/")[0])
        release = next(item for item in self.releases.values() if item.id == release_id)
        name = query["name"]
        if name in release.assets:
            return answer(422, {"message": "already_exists"})
        release.assets[name] = body
        release.asset_ids[name] = self.new_id()
        return answer(201, {"id": release.asset_ids[name], "name": name, "state": "uploaded"})

    def contents(self, method: str, path: str, query: dict[str, str], data: dict) -> HttpResponse:
        branch = query.get("ref") or data.get("branch") or "main"
        head = self.refs[branch]
        files = self.commits[head]
        blob_sha = hashlib.sha1(files.get(path, "").encode()).hexdigest()
        if method == "GET":
            if path not in files:
                return answer(404, {})
            content = base64.b64encode(files[path].encode()).decode()
            return answer(200, {"sha": blob_sha, "content": content, "encoding": "base64"})
        if method == "PUT":
            if path in files and data.get("sha") != blob_sha:
                return answer(409, {"message": "sha does not match"})
            text = base64.b64decode(data["content"]).decode()
            sha = self.commit({**files, path: text}, data["message"])
            self.parents[sha] = head
            self.refs[branch] = sha
            return answer(200, {"commit": {"sha": sha}})
        return answer(404, {})

    def is_ancestor(self, older: str, newer: str) -> bool:
        current: str | None = newer
        while current:
            if current == older:
                return True
            current = self.parents.get(current)
        return False


def release_json(release: FakeRelease) -> dict:
    return {
        "id": release.id,
        "tag_name": release.tag,
        "name": release.name,
        "assets": [
            {
                "id": release.asset_ids[name],
                "name": name,
                "state": "uploaded",
                "size": len(content),
            }
            for name, content in release.assets.items()
        ],
    }


def answer(status: int, payload: dict) -> HttpResponse:
    return HttpResponse(status=status, body=json.dumps(payload).encode())
