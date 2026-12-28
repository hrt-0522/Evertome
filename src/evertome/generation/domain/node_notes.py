"""ループのノードの結果のメモと、章のメモの言い方（#470、ADR 0083）。

ノードは人が読む短い説明（「最近の出来事」とトレースに出る）を返し、章の進み具合にも最後の結果を
残す。決まった文は日本語の文だけでなく、言い方の code と差し込む値も残す。画面は code から
画面の言語で言い直す（英語は clients/web/src/i18n/locales/notes.en.json。足りない code は
tests/domain/test_node_notes.py が見つける）。役が書いた文（所見・理由・検査の指摘）は
値に入れたまま訳さない。

値に入れられるもの：
- 文字と数
- 文字の並び（日本語は「、」でつなぐ）
- 別のメモ（Note）。条件で足す一言は、足さないときに空の文字を入れる
- メモの並び（そのままつなぐ）
- WORDS の名前の値（章や修正項目の状態など。日本語は名前に、画面は ID から引く）
"""

from dataclasses import dataclass, field
from typing import Any

from evertome.generation.domain.book import STATUS_LABELS as CHAPTER_STATUS_LABELS
from evertome.generation.domain.revisions import STATUS_LABELS as ITEM_STATUS_LABELS

NOTES: dict[str, str] = {
    # どのフェーズでも
    "round": "{round} 周目",
    "session_retry": "エラー（{streak} 回目）。試し直す",
    "session_gave_up": "エージェントのセッションのエラーが続いた（セッションのログを確かめる）",
    "session_error": "セッションのエラー",
    "codex_role": "Codex 未対応の役",
    "codex_output": "Codex の出力形式または執筆先が不正です",
    "output_invalid": "出力の形が違う：{message}",
    "output_missing": "構造化した出力を受け取れなかった",
    "skills_missing": "スキルが読み込まれていない：{skills}",
    "protected_changed": "守るファイルが書き換えられた（フックで止められない経路）：{files}",
    "protected_changed_more": (
        "守るファイルが書き換えられた（フックで止められない経路）：{files} ほか {more} 個"
    ),
    "machine_check_clean": "{summary}。機械の検査：問題なし",
    "machine_check_problems": "{summary}。機械の検査：{count} 件",
    "files_changed_none": "変えたファイル 0 個",
    "files_changed": "変えたファイル {count} 個（{files}）",
    "files_changed_more": "変えたファイル {count} 個（{files} ほか）",
    "gate_passed": "合格",
    "gate_failed": "不合格：{problems}",
    "review_verdict": "{reviewer}：{verdict}（誤り {errors} 件）",
    "triage": (
        "台帳の候補：自動で承認 {approved} 件、"
        "重複・正反対・多数派に逆らう・決定と矛盾するもので却下 {rejected} 件{replaced}"
    ),
    "triage_replaced": "（原稿の多数派に合わない決定 {count} 件を置き換えた）",
    # 計画
    "plan_no_requirements": "要件書がまだ確定していない",
    "plan_requirements": "要件書 {version}：{title}",
    "plan_detail_part": "{part} を細分化する",
    "plan_machine_errors": "機械の検査で {count} 件",
    "plan_machine_passed": "機械の検査は通った",
    "plan_held": "再計画案を採用せず直前の設計を維持",
    "plan_rejected": "{reason}；再計画は未承認：{errors}",
    "plan_return_limit": "{reason}；再計画の上限に到達",
    "plan_return_stale": "再計画後に要件か原稿が変更されたため保留",
    "plan_exhausted": "{rounds} 周で直りきらなかった。記録して進める",
    "plan_revise_outline": "{round} 周目：構成から直す",
    "plan_revise_parts": "{round} 周目：{parts} を直す",
    "plan_frozen": "設計書 {version} を確定した",
    "plan_outline": "構成：{parts} 部 {chapters} 章（細分化する部：{todo}）",
    "plan_outline_no_detail": "構成：{parts} 部 {chapters} 章（細分化する部：なし）",
    "plan_detail": "{part}：{chapters} 章 {sections} 節",
    # 実行
    "write_no_design": "確定した設計書がない（先に計画を動かす）",
    "write_design": (
        "設計書 {version}：{chapters} 章（合格 {passed}、要確認 {needs_human}、"
        "これから {todo}）。表紙の本文：{cover_status}"
    ),
    "write_waiting": "（素材待ちで後回し：{chapters}）",
    "write_none_left": "これからの章はない{waiting}",
    "write_picked": "{chapter} {title}（{attempt} 回目の試行）{waiting}",
    "write_passed": "{chapter} → 合格（台帳に {added} 件、矛盾 {conflicts} 件）",
    "write_recorded_failed": "{chapter} → {chapter_status}（{reason}）",
    "write_summary": (
        "合格 {passed} 章、要確認 {needs_human} 章{waiting}。表紙の本文：{cover_status}"
    ),
    "write_summary_waiting": (
        "、素材待ち {count} 章（画面の「あなたがやること」の手順で素材を置く）"
    ),
    "write_no_verify": "コードの検証はしない",
    "write_verify": "コード {count} 個を動かして確かめる",
    "write_verify_unsaved": "コードの検証：報告の出力のファイルが verify/ の下にない：{files}",
    "write_verify_result": (
        "コードの検証：{outcome}（動かした {runs} 件・失敗 {failed} 件・"
        "直してほしいこと {problems} 件）"
    ),
    "write_violation": (
        "役割の取り決め違反で無効（執筆が判定や設計書を、または検査役が原稿を書き換えた）"
    ),
    # 章のメモ
    "chapter_passed": "機械の検査と 2 つの検査役に合格（人はまだ読んでいない）",
    "chapter_passed_conflicts": (
        "機械の検査と 2 つの検査役に合格（人はまだ読んでいない）。"
        "台帳と矛盾した候補 {count} 件（write/conflicts.md）"
    ),
    "chapter_failed": "不合格",
    "chapter_imported_appendix": "取り込んだ付録の本文を使っている",
    "chapter_imported_cover": (
        "既にあった表紙の本文を使う（書き直すなら、修正項目の「章を書き直す」で表紙を選ぶ）"
    ),
    "chapter_rewritten": "修正項目 {item} で書き直し、機械の検査と 2 つの検査役に合格",
    # 仕上げ
    "finish_no_design": "設計書か進み具合がない（先に計画と実行を動かす）",
    "finish_chapters_left": "これからの章がある（先に実行で全章を書く）",
    "finish_groups": "{count} の部を読む（{titles}）",
    "finish_all_read": "すべての部を読んだ",
    "finish_group": "{title}（{pages} ページ、図 {figures} 枚）",
    "finish_review_title": "{part}（{review}）",
    "finish_review_title_cross": "全体を照らすレビュー",
    "finish_review_failed": "{title} はできなかった",
    "finish_review_done": "{title}：指摘 {count} 件",
    "finish_triaged": (
        "直す指摘 {automatic} 件、人が判断する指摘 {human} 件、"
        "台帳の候補 {candidates} 件（決定と矛盾 {conflicts} 件）。{triage}"
    ),
    "finish_no_batches": "直す指摘の束はもうない",
    "finish_batch": "束 {number}/{total}：{count} 件（{review}）",
    "finish_batch_skipped": "束を飛ばした（{count} 件）：{reason}",
    "finish_violation": "仕上げエージェントが取り決めに違反したので、この束は無効",
    "finish_fixed": "直した指摘 {done} 件、直さなかった指摘 {not_done} 件",
    "finish_reported": (
        "報告を作った。直した指摘 {fixed} 件、修正項目の候補 {items} 件。修正のフェーズへ"
    ),
    # 修正
    "revise_no_design": "確定した設計書がない（先に計画と実行を動かす）",
    "revise_loaded": "採用 {accepted} 件、要確認 {needs_human} 件{checks}{released}",
    "revise_loaded_checks": "（機械の検査：足した {added} 件、もう出てこない {gone} 件）",
    "revise_loaded_released": "（途中で終わった {count} 件を採用に戻した）",
    "revise_none_to_judge": "振り分ける候補はない",
    "revise_judge_batch": "{count} 件を振り分ける（残り {left} 件）：{items}",
    "revise_judged": "採用 {fix} 件、重複 {duplicate} 件、問題なし {not_a_problem} 件",
    "revise_judging_skipped": "振り分けをこの実行では止めた（候補はそのまま残す）",
    "revise_none_accepted": "採用した修正項目はもうない",
    "revise_picked": "{item}（{pages}）{problem}",
    "revise_rewrite": "{item}（{chapter} を書き直す）{problem}",
    "revise_rewrite_continue": "{item}（{chapter} を前の試行の続きから書き直す）{problem}",
    "revise_ledger": (
        "（台帳の候補 {added} 件、決定と矛盾 {conflicts} 件。{triage}。足した修正項目 {items} 件）"
    ),
    "revise_rewritten": "{item} → {chapter} を書き直した{ledger}",
    "revise_rewrite_next": "{item} → {chapter} の書き直しを次の試行で続ける（{reason}）",
    "revise_rewrite_reverted": "{item} → {item_status}。{chapter} は書き直す前に戻した",
    "revise_fixed": "{item} → 直した{ledger}",
    "revise_unfixed": "{item} → {item_status}（{reason}）",
    "revise_summary": "直した {fixed} 件、要確認 {needs_human} 件",
    "revise_review_verdict": "{reviewer}：{verdict}（修正項目 {resolved}、誤り {errors} 件）",
    "revise_violation": (
        "役割の取り決め違反で無効（直す役が判定や修正項目を、または検査役が原稿を書き換えた）"
    ),
}

# ID で残し、日本語では名前で言う値（値の名前 → ID → 名前）。画面は同じ ID を辞書で引く
WORDS: dict[str, dict[str, str]] = {
    "chapter_status": {**CHAPTER_STATUS_LABELS, "waiting_assets": "素材待ち", "failed": "不合格"},
    "item_status": ITEM_STATUS_LABELS,
    "reviewer": {"content": "内容の検査", "citations": "出典の検査"},
    "review": {"text": "一貫性", "figures": "図"},
    "verdict": {"passed": "合格", "failed": "不合格"},
    "outcome": {"succeeded": "成功", "failed": "失敗"},
    "resolved": {"yes": "直った", "no": "まだ"},
}

LIST_SEPARATOR = "、"


@dataclass(frozen=True)
class Note:
    """メモ 1 つ：言い方の code と、差し込む値。"""

    code: str
    values: dict[str, Any] = field(default_factory=dict)

    def text(self) -> str:
        """日本語の文。"""
        return NOTES[self.code].format(
            **{name: japanese(name, value) for name, value in self.values.items()}
        )

    def stored(self) -> dict[str, Any]:
        """記録に残す形（JSON にできる値だけ）。"""
        return {"code": self.code, "values": stored_value(self.values)}

    def result(self) -> dict[str, Any]:
        """NodeResult に渡す引数（note・note_code・note_values）。"""
        return {"note": self.text(), "note_code": self.code, "note_values": self.stored()["values"]}


def note(code: str, **values: Any) -> Note:
    if code not in NOTES:
        raise KeyError(f"メモの言い方がない：{code}")
    return Note(code, values)


def noted(code: str, **values: Any) -> dict[str, Any]:
    """NodeResult(..., **noted("round", round=2)) と書くための近道。"""
    return note(code, **values).result()


def japanese(name: str, value: Any) -> str:
    if isinstance(value, Note):
        return value.text()
    if isinstance(value, list):
        if all(isinstance(part, Note) for part in value):
            return "".join(part.text() for part in value)
        return LIST_SEPARATOR.join(str(part) for part in value)
    if name in WORDS and isinstance(value, str):
        return WORDS[name].get(value, value)
    return str(value)


def stored_value(value: Any) -> Any:
    if isinstance(value, Note):
        return value.stored()
    if isinstance(value, dict):
        return {name: stored_value(part) for name, part in value.items()}
    if isinstance(value, list):
        return [stored_value(part) for part in value]
    return value


def from_stored(data: dict[str, Any] | None) -> Note | None:
    """記録に残した形から戻す（文脈に入れて次のノードへ渡したメモなど）。"""
    if not data or data.get("code") not in NOTES:
        return None
    return Note(data["code"], {name: restored(part) for name, part in data["values"].items()})


def restored(value: Any) -> Any:
    if isinstance(value, dict) and set(value) == {"code", "values"}:
        return from_stored(value) or ""
    if isinstance(value, list):
        return [restored(part) for part in value]
    return value


def put_note(target: Any, value: "Note | str") -> None:
    """章の進み具合などに最後の結果を残す（決まった文なら code と値も、役の文なら文だけ）。"""
    if isinstance(value, Note):
        stored = value.stored()
        target.note, target.note_code, target.note_values = (
            value.text(),
            stored["code"],
            stored["values"],
        )
    else:
        target.note, target.note_code, target.note_values = value, "", {}


def text_of(value: "Note | str") -> str:
    return value.text() if isinstance(value, Note) else value


def checked(summary: "Note | str", problems: list[Any]) -> Note:
    """変えたファイルと、機械の検査の結果（検査役に渡す前のノードのメモ）。"""
    if problems:
        return note("machine_check_problems", summary=summary, count=len(problems))
    return note("machine_check_clean", summary=summary)
