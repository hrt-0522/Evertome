"""逐節の教材検査と上限時の代替。"""

from evertome.generation.domain.series import (
    missing_line,
    normalized,
)

from .detail import PartDetail, SectionPlan
from .materials import Explanation, MaterialFinding, Practice
from .practice import practice_errors
from .reader import reader_errors
from .wording import editorial, supplement


def practice_issues(detail: PartDetail, style: str = "") -> list[tuple[str, SectionPlan, int, str]]:
    """新規の計画に適用する。確定済みの文字列の設計書はそのまま読める。"""
    issues = []
    for chapter in detail.chapters:
        sections = [(section, _plots(section)) for section in chapter.sections]
        uses_line = any(plots for _, plots in sections)
        seen: set[tuple[tuple[str, str], ...]] = set()
        for section, plots in sections:
            for i, point in enumerate(section.points):
                reasons = (
                    reader_errors(point, style, uses_line) if isinstance(point, Explanation) else []
                )
                if i == 0 and missing_line(section.title, plots):
                    reasons.append(
                        "【設計】節題の数直線と印を同じ節の series または paper.number_line に指定"
                    )
                reasons.extend(_settings(point, seen))
                if reasons:
                    issues.append((chapter.chapter_id, section, i, "、".join(reasons)))
    return issues


def _plots(section: SectionPlan) -> list[set[str]]:
    return [
        set[str](line.metrics)
        for item in section.points
        if isinstance(item, Explanation)
        and item.practice
        and (line := item.practice.series or item.practice.number_line)
    ]


def _settings(point: Explanation | str, seen: set[tuple[tuple[str, str], ...]]) -> list[str]:
    reasons = []
    if isinstance(point, Explanation) and "svg" in point.kinds and not point.svg:
        reasons.append("【設計】選択した図の svg に手順と説明を指定")
    if isinstance(point, Explanation) and point.reading_only and not point.practice:
        if any(getattr(point, k) is None for k in point.kinds):
            reasons.append("選択した教材の設定がない")
    elif isinstance(point, str) or not point.practice:
        reasons.append("読者の誤解、予想、観察、別条件の practice がない")
    else:
        p = point.practice
        reasons.extend(_questions(p, point.fallback))
        signature = tuple(sorted((normalized(t.question), normalized(t.why)) for t in p.trials))
        if signature in seen:
            reasons.append("同じ予想と確認の重複。観察する量か別条件を見直す")
        seen.add(signature)
        reasons.extend(_selected(point))
    return reasons


def _selected(point: Explanation) -> list[str]:
    reasons = []
    for kind in point.kinds:
        if getattr(point, kind) is None:
            reasons.append(f"{kind} の設定がない")
    if point.editor and point.editor.language != "python-int-v1":
        reasons.append("未対応の言語。実行を求めず紙面で結果を比較する")
    return reasons


def _questions(p: Practice, fallback: str) -> list[str]:
    reasons = practice_errors(p)
    if not editorial(fallback) and not supplement(p, fallback):
        reasons.append("【設計】fallback は読者向けの別手順にし、編集指示や設問の再掲を除く")
    if any(editorial(x) for x in (p.action, p.observe, p.misconception)):
        reasons.append("【設計】操作説明に編集指示を含めず読者の言葉に直す")
    for j, trial in enumerate(p.trials):
        if trial.question in p.anchor:
            reasons.append("【設計】anchor は問いを含まない導入段落の語句にする")
        if any(
            editorial(x)
            for x in (
                trial.condition,
                trial.question,
                trial.why,
                trial.result,
                *trial.options,
            )
        ):
            reasons.append(f"【設計】trials[{j}] の編集指示を除き読者向けの文に直す")
    return reasons


def use_static_alternatives(detail: PartDetail) -> bool:
    """上限でも使えない操作は配信せず、目標と代替を残す。"""
    issues = practice_issues(detail)
    for _, section, i, reason in issues:
        point = section.points[i]
        if isinstance(point, str):
            continue
        if "【設計】" in reason:
            continue
        trial = point.practice
        if trial:
            paper = trial.model_copy(
                update={
                    "mode": "paper",
                    "series": None,
                    "trials": [t.model_copy(update={"values": []}) for t in trial.trials],
                }
            )
            point.practice = (
                None if trial.series or practice_errors(paper) or "重複" in reason else paper
            )
        point.findings.append(
            MaterialFinding(
                topic=point.topic,
                goal=point.goal,
                kind=point.kinds[0] if point.kinds else "svg",
                category="gap" if "未対応" in reason else "configuration",
                need=trial.mode if trial else point.goal,
                template="none",
                attempted=reason,
                fallback=point.fallback,
            )
        )
        point.kinds = [k for k in point.kinds if getattr(point, k) is not None]
        if point.editor and point.editor.language != "python-int-v1":
            point.kinds.remove("editor")
            point.editor = None
            point.link = None
    return bool(issues)
