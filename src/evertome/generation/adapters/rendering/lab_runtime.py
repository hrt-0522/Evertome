"""掲載コードの実行環境（Pyodide・QuickJS）のファイル。検査と画面のサーバーが同じものを使う。

初めて使うときに固定した入手元から取り、指紋を確かめて本の外のキャッシュに置く（ADR 0116・0123）。
"""

import hashlib
import json
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

LIMIT = 25 * 1024 * 1024
LOCK: dict[str, list[str]] = json.loads(
    Path(__file__).with_name("lab-runtime.json").read_text(encoding="utf-8")
)


def lab_file(name: str, offline: bool = False) -> bytes:
    """指紋の合うファイルの中身。一覧にない名前は KeyError、取れない・合わないときは ValueError。"""
    url, raw, expected = LOCK[name]
    folder = Path(os.environ.get("EVERTOME_LAB_RUNTIME", Path.home() / ".cache/evertome/lab-v1"))
    file = folder / name
    if not file.exists():
        if offline or "EVERTOME_LAB_RUNTIME" in os.environ:
            raise ValueError(f"検査環境に {name} がありません")
        with urlopen(url, timeout=60) as response:
            data = response.read(LIMIT + 1)
        if len(data) > LIMIT or hashlib.sha256(data).hexdigest() != raw:
            raise ValueError(f"{name} の取得時の指紋が不一致")
        if name.endswith(".mjs"):
            data = data.replace(b'"@jitl/quickjs-ffi-types"', b'"./types.mjs"')
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
            tmp.write(data)
        Path(tmp.name).replace(file)
    with file.open("rb") as stream:
        content = stream.read(LIMIT + 1)
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"{name} の検査用の指紋が不一致")
    return content
