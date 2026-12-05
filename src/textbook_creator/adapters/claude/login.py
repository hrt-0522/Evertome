"""エージェントが使う、アプリ専用のログイン（domain/ports.py の AgentLogin の実装）。

ターミナルの claude とログインを分けるため、エージェントを起こすときは必ず次の 2 つを渡す。

- CLAUDE_CONFIG_DIR：アプリ専用の設定の置き場所。claude はログインの情報（macOS のキーチェーンの
  項目も）を設定の置き場所ごとに分けるので、ターミナルの ~/.claude とキーチェーンには触れない
- CLAUDE_CODE_OAUTH_TOKEN：本人が `claude setup-token` で作った長期トークン（サブスクリプション）

ANTHROPIC_API_KEY と ANTHROPIC_AUTH_TOKEN は空にして渡す。手元の環境に残っていても、それが
長期トークンより先に使われ、従量課金になることがないようにする（API キーは使わない方針）。

保存の置き場所は、macOS では ~/Library/Application Support/Textbook Creator、ほかでは
~/.local/share/textbook-creator。TEXTBOOK_APP_DATA_DIR で変えられる（テスト用）。
フォルダは本人だけが読める形（0700）にし、トークンのファイルも 0600 にする。
"""

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from textbook_creator.common.files import read_json, write_json_atomic
from textbook_creator.domain.agent_login import LoginStatus, check_token

APP_DATA_ENV = "TEXTBOOK_APP_DATA_DIR"
LOGIN_FILE = "login.json"
CONFIG_DIR = "claude"  # CLAUDE_CONFIG_DIR に渡す、アプリ専用の設定の置き場所
CHECK_LOG = "login-check.jsonl"
CHECK_MODEL = "haiku"  # 確かめるだけなので、いちばん軽いモデルで 1 回だけ問い合わせる

# ログインで動けなかったときの、人に向けた知らせ（画面・通知・待ちの理由に出す）
LOGIN_NOTICE = (
    "アプリのログインが使えません（トークンが未設定か、期限切れ）。"
    "本の一覧の「アプリのログイン」で、claude setup-token のトークンを入れ直してください"
)


def default_data_dir() -> Path:
    configured = os.environ.get(APP_DATA_ENV)
    if configured:
        return Path(configured)
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "Textbook Creator"
    return home / ".local" / "share" / "textbook-creator"


def now() -> datetime:
    return datetime.now(UTC)


def parse_time(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if isinstance(value, str) and value else None


class AppLogin:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or default_data_dir()

    @property
    def login_path(self) -> Path:
        return self.data_dir / LOGIN_FILE

    @property
    def config_dir(self) -> Path:
        return self.data_dir / CONFIG_DIR

    # ---- エージェントに渡すもの ----

    def agent_environment(self) -> dict[str, str]:
        """エージェント（claude）を起こすときに渡す環境変数。呼ばれるたびに読み直す。

        読み直すので、画面でトークンを入れ直せば、動いているループの次のセッションから使われる。
        """
        self.prepare_dirs()
        environment = {
            "CLAUDE_CONFIG_DIR": str(self.config_dir),
            "ANTHROPIC_API_KEY": "",
            "ANTHROPIC_AUTH_TOKEN": "",
        }
        token = self.token()
        if token:
            environment["CLAUDE_CODE_OAUTH_TOKEN"] = token
        return environment

    def token(self) -> str | None:
        token = self.read().get("token")
        return token if isinstance(token, str) and token else None

    # ---- 画面から ----

    def status(self) -> LoginStatus:
        data = self.read()
        failure = data.get("failure") or {}
        check = data.get("check") or {}
        return LoginStatus(
            configured=bool(data.get("token")),
            saved_at=parse_time(data.get("saved_at")),
            failed_at=parse_time(failure.get("at")),
            failure_message=failure.get("message"),
            checked_at=parse_time(check.get("at")),
            check_ok=check.get("ok"),
            check_message=check.get("message"),
        )

    def save_token(self, token: str) -> LoginStatus:
        value = check_token(token)
        self.write({"token": value, "saved_at": now().isoformat()})
        return self.status()

    def clear(self) -> LoginStatus:
        self.login_path.unlink(missing_ok=True)
        return self.status()

    async def verify(self) -> LoginStatus:
        # session.py はこのモジュールを使うので、ここで読み込む（循環を避ける）
        from claude_agent_sdk import ClaudeAgentOptions

        from textbook_creator.adapters.claude.session import run_session

        options = ClaudeAgentOptions(
            system_prompt="ログインの確認です。OK とだけ答えてください。",
            allowed_tools=[],
            permission_mode="dontAsk",
            setting_sources=[],
            model=CHECK_MODEL,
            max_turns=1,
            cwd=str(self.data_dir),
        )
        outcome = await run_session("OK", options, self.data_dir / CHECK_LOG, login=self)
        if outcome.status == "ok":
            ok, message = True, "使えます"
        elif outcome.status == "unauthenticated":
            ok, message = False, outcome.error_message or LOGIN_NOTICE
        elif outcome.status == "unavailable":
            ok, message = None, "利用枠の上限で確かめられませんでした。時間をおいてもう一度"
        else:
            ok, message = False, outcome.error_message or "確かめられませんでした"
        data = self.read()
        if data:
            data["check"] = {"at": now().isoformat(), "ok": ok, "message": message}
            self.write(data)
        return self.status()

    # ---- セッションの結果から（session.py） ----

    def record_failure(self, message: str) -> None:
        data = self.read()
        data["failure"] = {"at": now().isoformat(), "message": message}
        self.write(data)

    def record_success(self) -> None:
        """ログインで動けたら、前の失敗の印を消す（ないときは書かない）。"""
        data = self.read()
        if data.get("failure"):
            data.pop("failure")
            self.write(data)

    # ---- ファイル ----

    def prepare_dirs(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self.data_dir, 0o700)

    def read(self) -> dict[str, Any]:
        data = read_json(self.login_path, {})
        return data if isinstance(data, dict) else {}

    def write(self, data: dict[str, Any]) -> None:
        self.prepare_dirs()
        write_json_atomic(self.login_path, data)
        os.chmod(self.login_path, 0o600)
