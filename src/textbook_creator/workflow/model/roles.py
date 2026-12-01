"""役（エージェントの設定一式）。ノードは役を名前で参照する。"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from textbook_creator.workflow.model.results import NodeContext, NodeResult

PromptBuilder = Callable[["NodeContext"], str]
PathsResolver = Callable[["NodeContext"], list[Path]]
OutputHandler = Callable[["NodeContext", Any], "NodeResult | str"]
DomainsResolver = Callable[["NodeContext"], list[str]]


@dataclass(frozen=True)
class Role:
    name: str
    allowed_tools: tuple[str, ...]
    prompt: PromptBuilder
    # 読ませるスキルの名前。空なら「スキルなし」。"all" のような曖昧な指定はしない
    skills: tuple[str, ...] = ()
    # 必ず使うべきスキル。使われなかったら警告（skill.unused）にする
    required_skills: tuple[str, ...] = ()
    # 書き込みをフックで止めるファイルとフォルダ（文脈によって変わるので関数で渡す）
    protected_paths: PathsResolver | None = None
    # 守るファイルのうち、人が画面でいつでも書き換えるもの。フックでは止めるが、セッションの前後で
    # 変わっていても取り決め違反にしない（人の操作をエージェントのせいにしないため）
    shared_paths: PathsResolver | None = None
    # 構造化した出力の形（JSON Schema）と、それを受け取る関数
    output_schema: dict[str, Any] | None = None
    output_handler: OutputHandler | None = None
    model: str | None = None
    max_turns: int | None = 500
    max_budget_usd: float | None = 60.0
    # 作業フォルダ（project_root）の設定と CLAUDE.md だけを読む（個人の ~/.claude は読まない）
    setting_sources: tuple[str, ...] = ("project",)
    # allowed_tools にない道具は聞かずに断る（人が見ていないので）
    permission_mode: str = "dontAsk"
    description: str = ""
    # Bash を OS のサンドボックス（macOS は Seatbelt）の中だけで動かす設定。
    # コードを動かす役だけが持つ。
    # 中身は Claude Code の settings の sandbox と同じ形（enabled・network.allowedDomains など）
    sandbox: dict[str, Any] | None = None
    # サンドボックスの通信先に、文脈によって足すドメイン（sandbox があるときだけ効く）
    extra_domains: DomainsResolver | None = None
    # セッションに足す環境変数（Bash の子プロセスにも渡る）
    env: dict[str, str] = field(default_factory=dict)

    def sandbox_for(self, node_context: "NodeContext") -> dict[str, Any] | None:
        """この回のサンドボックスの設定（文脈によって足すドメインを通信先に加える）。"""
        if self.sandbox is None or self.extra_domains is None:
            return self.sandbox
        network = dict(self.sandbox.get("network") or {})
        domains = list(network.get("allowedDomains", []))
        domains += [domain for domain in self.extra_domains(node_context) if domain not in domains]
        return {**self.sandbox, "network": {**network, "allowedDomains": domains}}

    def describe(self) -> dict[str, Any]:
        """graph.json とダッシュボードに出す形。関数は名前だけにする。"""
        return {
            "name": self.name,
            "description": self.description,
            "allowed_tools": list(self.allowed_tools),
            "skills": list(self.skills),
            "required_skills": list(self.required_skills),
            "protected_paths": function_name(self.protected_paths),
            "shared_paths": function_name(self.shared_paths),
            "output_schema": (self.output_schema or {}).get("title")
            if self.output_schema
            else None,
            "output_handler": function_name(self.output_handler),
            "prompt": function_name(self.prompt),
            "model": self.model,
            "max_turns": self.max_turns,
            "max_budget_usd": self.max_budget_usd,
            "setting_sources": list(self.setting_sources),
            "permission_mode": self.permission_mode,
            "sandbox": None
            if self.sandbox is None
            else {
                "enabled": bool(self.sandbox.get("enabled")),
                "allowed_domains": list(
                    (self.sandbox.get("network") or {}).get("allowedDomains", [])
                ),
                "extra_domains": function_name(self.extra_domains),
            },
        }


def function_name(function: Callable[..., Any] | None) -> str | None:
    if function is None:
        return None
    return getattr(function, "__qualname__", repr(function))
