"""スキルの取りこぼしの検査（起動の前・開始時・終了後の 3 回）。"""

from pathlib import Path

from textbook_creator.workflow.model import Registry


def skill_file(project_root: Path, skill: str) -> Path:
    return project_root / ".claude" / "skills" / skill / "SKILL.md"


def missing_on_disk(project_root: Path, registry: Registry, role_names: list[str]) -> list[str]:
    """起動の前：役が使うスキルのファイルがあるか（なければ利用枠を使う前に止める）。"""
    problems = []
    for role_name in role_names:
        role = registry.roles[role_name]
        for skill in {*role.skills, *role.required_skills}:
            if not skill_file(project_root, skill).exists():
                problems.append(
                    f"役 {role_name} のスキル {skill} がありません"
                    f"（{skill_file(project_root, skill)}）"
                )
        for skill in role.required_skills:
            if skill not in role.skills:
                problems.append(f"役 {role_name} の必須スキル {skill} が skills にありません")
    return problems


def missing_at_start(configured: tuple[str, ...], loaded: list[str] | None) -> list[str]:
    """開始時：設定したスキルが init の一覧に入っているか。"""
    if loaded is None:
        return []  # init が届かなかったときは判定しない（別の誤りとして扱う）
    loaded_names = {name.split(":")[-1] for name in loaded}
    return [skill for skill in configured if skill not in loaded_names]


def unused_after(required: tuple[str, ...], used: list[str]) -> list[str]:
    """終了後：必須のスキルが Skill の道具で呼ばれたか。"""
    used_names = {name.split(":")[-1] for name in used}
    return [skill for skill in required if skill not in used_names]
