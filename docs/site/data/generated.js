window.TC_DOCS = window.TC_DOCS || {};
window.TC_DOCS.generated = {
 "graphs": [
  {
   "name": "plan",
   "version": "1",
   "label": "計画",
   "entry": "load_requirements",
   "nodes": [
    {
     "id": "load_requirements",
     "kind": "function",
     "label": "要件書を読む",
     "role": null,
     "function": "load_requirements",
     "subgraph": null,
     "outcomes": [
      "ready",
      "parts",
      "missing"
     ]
    },
    {
     "id": "outline",
     "kind": "agent",
     "label": "構成を決める",
     "role": "planner_outline",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "pick_part",
     "kind": "function",
     "label": "部を選ぶ",
     "role": null,
     "function": "pick_part",
     "subgraph": null,
     "outcomes": [
      "found",
      "none_left"
     ]
    },
    {
     "id": "detail",
     "kind": "agent",
     "label": "部を細分化する",
     "role": "planner_detail",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "validate_design",
     "kind": "function",
     "label": "機械の検査",
     "role": null,
     "function": "validate_design",
     "subgraph": null,
     "outcomes": [
      "valid",
      "invalid"
     ]
    },
    {
     "id": "review",
     "kind": "agent",
     "label": "計画レビュー",
     "role": "plan_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "passed",
      "failed",
      "error",
      "violated"
     ]
    },
    {
     "id": "route",
     "kind": "function",
     "label": "直す場所を決める",
     "role": null,
     "function": "route",
     "subgraph": null,
     "outcomes": [
      "passed",
      "revise_outline",
      "revise_parts",
      "exhausted"
     ]
    },
    {
     "id": "freeze_design",
     "kind": "function",
     "label": "設計書を確定する",
     "role": null,
     "function": "freeze_design",
     "subgraph": null,
     "outcomes": [
      "frozen",
      "held"
     ]
    },
    {
     "id": "outline_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "outline_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "detail_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "detail_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "review_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "review_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "set_aside",
     "kind": "end",
     "label": "再計画を保留",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "planned",
     "kind": "end",
     "label": "設計書ができた",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "no_requirements",
     "kind": "end",
     "label": "要件書がない",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "failed",
     "kind": "end",
     "label": "エラーが続いた",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "load_requirements",
     "on": "ready",
     "when": null,
     "target": "outline",
     "label": ""
    },
    {
     "source": "load_requirements",
     "on": "parts",
     "when": null,
     "target": "pick_part",
     "label": ""
    },
    {
     "source": "load_requirements",
     "on": "missing",
     "when": null,
     "target": "no_requirements",
     "label": ""
    },
    {
     "source": "outline",
     "on": "done",
     "when": null,
     "target": "pick_part",
     "label": ""
    },
    {
     "source": "outline",
     "on": "*",
     "when": null,
     "target": "outline_error",
     "label": ""
    },
    {
     "source": "outline_error",
     "on": "retry",
     "when": null,
     "target": "outline",
     "label": ""
    },
    {
     "source": "outline_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "pick_part",
     "on": "found",
     "when": null,
     "target": "detail",
     "label": ""
    },
    {
     "source": "pick_part",
     "on": "none_left",
     "when": null,
     "target": "validate_design",
     "label": ""
    },
    {
     "source": "detail",
     "on": "done",
     "when": null,
     "target": "pick_part",
     "label": ""
    },
    {
     "source": "detail",
     "on": "*",
     "when": null,
     "target": "detail_error",
     "label": ""
    },
    {
     "source": "detail_error",
     "on": "retry",
     "when": null,
     "target": "detail",
     "label": ""
    },
    {
     "source": "detail_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "validate_design",
     "on": "valid",
     "when": null,
     "target": "review",
     "label": ""
    },
    {
     "source": "validate_design",
     "on": "invalid",
     "when": null,
     "target": "route",
     "label": "機械の指摘"
    },
    {
     "source": "review",
     "on": "passed",
     "when": null,
     "target": "route",
     "label": ""
    },
    {
     "source": "review",
     "on": "failed",
     "when": null,
     "target": "route",
     "label": "レビューの指摘"
    },
    {
     "source": "review",
     "on": "*",
     "when": null,
     "target": "review_error",
     "label": ""
    },
    {
     "source": "review_error",
     "on": "retry",
     "when": null,
     "target": "review",
     "label": ""
    },
    {
     "source": "review_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "route",
     "on": "passed",
     "when": null,
     "target": "freeze_design",
     "label": ""
    },
    {
     "source": "route",
     "on": "exhausted",
     "when": null,
     "target": "freeze_design",
     "label": "指摘を記録して確定"
    },
    {
     "source": "route",
     "on": "revise_outline",
     "when": null,
     "target": "outline",
     "label": "構成から直す"
    },
    {
     "source": "route",
     "on": "revise_parts",
     "when": null,
     "target": "pick_part",
     "label": "部だけ直す"
    },
    {
     "source": "freeze_design",
     "on": "held",
     "when": null,
     "target": "set_aside",
     "label": ""
    },
    {
     "source": "freeze_design",
     "on": "frozen",
     "when": null,
     "target": "planned",
     "label": ""
    }
   ]
  },
  {
   "name": "chapter",
   "version": "2",
   "label": "章の試行",
   "entry": "prepare_round",
   "nodes": [
    {
     "id": "prepare_round",
     "kind": "function",
     "label": "周を始める",
     "role": null,
     "function": "prepare_round",
     "subgraph": null,
     "outcomes": [
      "ready",
      "stale"
     ]
    },
    {
     "id": "writer",
     "kind": "agent",
     "label": "執筆",
     "role": "writer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "prepare_review",
     "kind": "function",
     "label": "差分と書き出し",
     "role": null,
     "function": "prepare_review",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "content_reviewer",
     "kind": "agent",
     "label": "内容の検査",
     "role": "content_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "citation_reviewer",
     "kind": "agent",
     "label": "出典の検査",
     "role": "citation_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "plan_verify",
     "kind": "function",
     "label": "検証するか",
     "role": null,
     "function": "plan_verify",
     "subgraph": null,
     "outcomes": [
      "verify",
      "skip"
     ]
    },
    {
     "id": "code_verifier",
     "kind": "agent",
     "label": "コードの検証",
     "role": "code_verifier",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "verify_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "verify_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "gate",
     "kind": "function",
     "label": "関門",
     "role": null,
     "function": "gate",
     "subgraph": null,
     "outcomes": [
      "passed",
      "failed"
     ]
    },
    {
     "id": "mark_invalid",
     "kind": "function",
     "label": "無効にする",
     "role": null,
     "function": "mark_invalid",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "writer_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "writer_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "content_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "content_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "citation_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "citation_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "passed",
     "kind": "end",
     "label": "合格",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "failed",
     "kind": "end",
     "label": "不合格",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "prepare_round",
     "on": "stale",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "prepare_round",
     "on": "ready",
     "when": null,
     "target": "writer",
     "label": ""
    },
    {
     "source": "writer",
     "on": "done",
     "when": null,
     "target": "prepare_review",
     "label": ""
    },
    {
     "source": "writer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "writer",
     "on": "error",
     "when": null,
     "target": "writer_error",
     "label": ""
    },
    {
     "source": "writer_error",
     "on": "retry",
     "when": null,
     "target": "writer",
     "label": ""
    },
    {
     "source": "writer_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "prepare_review",
     "on": "ready",
     "when": null,
     "target": "content_reviewer",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "done",
     "when": null,
     "target": "citation_reviewer",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "error",
     "when": null,
     "target": "content_error",
     "label": ""
    },
    {
     "source": "content_error",
     "on": "retry",
     "when": null,
     "target": "content_reviewer",
     "label": ""
    },
    {
     "source": "content_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "done",
     "when": null,
     "target": "plan_verify",
     "label": ""
    },
    {
     "source": "plan_verify",
     "on": "verify",
     "when": null,
     "target": "code_verifier",
     "label": ""
    },
    {
     "source": "plan_verify",
     "on": "skip",
     "when": null,
     "target": "gate",
     "label": ""
    },
    {
     "source": "code_verifier",
     "on": "done",
     "when": null,
     "target": "gate",
     "label": ""
    },
    {
     "source": "code_verifier",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "code_verifier",
     "on": "error",
     "when": null,
     "target": "verify_error",
     "label": ""
    },
    {
     "source": "verify_error",
     "on": "retry",
     "when": null,
     "target": "code_verifier",
     "label": ""
    },
    {
     "source": "verify_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "error",
     "when": null,
     "target": "citation_error",
     "label": ""
    },
    {
     "source": "citation_error",
     "on": "retry",
     "when": null,
     "target": "citation_reviewer",
     "label": ""
    },
    {
     "source": "citation_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "gate",
     "on": "passed",
     "when": null,
     "target": "passed",
     "label": ""
    },
    {
     "source": "gate",
     "on": "failed",
     "when": "rounds_left",
     "target": "prepare_round",
     "label": "次の周"
    },
    {
     "source": "gate",
     "on": "failed",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "mark_invalid",
     "on": "set",
     "when": null,
     "target": "failed",
     "label": ""
    }
   ]
  },
  {
   "name": "write",
   "version": "2",
   "label": "実行",
   "entry": "load_design",
   "nodes": [
    {
     "id": "load_design",
     "kind": "function",
     "label": "設計書を読む",
     "role": null,
     "function": "load_design",
     "subgraph": null,
     "outcomes": [
      "ready",
      "missing"
     ]
    },
    {
     "id": "pick_chapter",
     "kind": "function",
     "label": "次の章",
     "role": null,
     "function": "pick_chapter",
     "subgraph": null,
     "outcomes": [
      "found",
      "none_left"
     ]
    },
    {
     "id": "chapter_attempt",
     "kind": "subgraph",
     "label": "章の試行",
     "role": null,
     "function": null,
     "subgraph": "chapter",
     "outcomes": [
      "passed",
      "failed"
     ]
    },
    {
     "id": "record_passed",
     "kind": "function",
     "label": "合格を記録",
     "role": null,
     "function": "record_passed",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "record_failed",
     "kind": "function",
     "label": "不合格を記録",
     "role": null,
     "function": "record_failed",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "summarize",
     "kind": "function",
     "label": "まとめる",
     "role": null,
     "function": "summarize",
     "subgraph": null,
     "outcomes": [
      "all_passed",
      "some_set_aside"
     ]
    },
    {
     "id": "written",
     "kind": "end",
     "label": "全章が合格した",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "set_aside",
     "kind": "end",
     "label": "要確認か素材待ちの章がある",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "no_design",
     "kind": "end",
     "label": "設計書がない",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "load_design",
     "on": "ready",
     "when": null,
     "target": "pick_chapter",
     "label": ""
    },
    {
     "source": "load_design",
     "on": "missing",
     "when": null,
     "target": "no_design",
     "label": ""
    },
    {
     "source": "pick_chapter",
     "on": "found",
     "when": null,
     "target": "chapter_attempt",
     "label": ""
    },
    {
     "source": "pick_chapter",
     "on": "none_left",
     "when": null,
     "target": "summarize",
     "label": ""
    },
    {
     "source": "chapter_attempt",
     "on": "passed",
     "when": null,
     "target": "record_passed",
     "label": ""
    },
    {
     "source": "chapter_attempt",
     "on": "failed",
     "when": null,
     "target": "record_failed",
     "label": ""
    },
    {
     "source": "record_passed",
     "on": "recorded",
     "when": null,
     "target": "pick_chapter",
     "label": ""
    },
    {
     "source": "record_failed",
     "on": "recorded",
     "when": null,
     "target": "pick_chapter",
     "label": ""
    },
    {
     "source": "summarize",
     "on": "all_passed",
     "when": null,
     "target": "written",
     "label": ""
    },
    {
     "source": "summarize",
     "on": "some_set_aside",
     "when": null,
     "target": "set_aside",
     "label": ""
    }
   ]
  },
  {
   "name": "finish",
   "version": "3",
   "label": "仕上げ",
   "entry": "load_finish",
   "nodes": [
    {
     "id": "load_finish",
     "kind": "function",
     "label": "仕上げを始める",
     "role": null,
     "function": "load_finish",
     "subgraph": null,
     "outcomes": [
      "ready",
      "missing"
     ]
    },
    {
     "id": "pick_group",
     "kind": "function",
     "label": "次の部",
     "role": null,
     "function": "pick_group",
     "subgraph": null,
     "outcomes": [
      "found",
      "none_left"
     ]
    },
    {
     "id": "part_reviewer",
     "kind": "agent",
     "label": "一貫性レビュー（部）",
     "role": "part_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "part_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "part_review_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "part_give_up",
     "kind": "function",
     "label": "できなかった",
     "role": null,
     "function": "give_up_part_review",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "has_figures",
     "kind": "function",
     "label": "図があるか",
     "role": null,
     "function": "has_figures",
     "subgraph": null,
     "outcomes": [
      "yes",
      "no"
     ]
    },
    {
     "id": "figure_reviewer",
     "kind": "agent",
     "label": "図のレビュー（部）",
     "role": "figure_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "figure_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "figure_review_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "figure_give_up",
     "kind": "function",
     "label": "できなかった",
     "role": null,
     "function": "give_up_figure_review",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "next_group",
     "kind": "function",
     "label": "次へ",
     "role": null,
     "function": "next_group",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "cross_reviewer",
     "kind": "agent",
     "label": "全体を照らすレビュー",
     "role": "cross_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "cross_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "cross_review_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "cross_give_up",
     "kind": "function",
     "label": "できなかった",
     "role": null,
     "function": "give_up_cross_review",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "merge_findings",
     "kind": "function",
     "label": "指摘をまとめる",
     "role": null,
     "function": "merge_findings",
     "subgraph": null,
     "outcomes": [
      "has_fixes",
      "no_fixes"
     ]
    },
    {
     "id": "pick_batch",
     "kind": "function",
     "label": "次の束",
     "role": null,
     "function": "pick_batch",
     "subgraph": null,
     "outcomes": [
      "found",
      "none_left"
     ]
    },
    {
     "id": "finisher",
     "kind": "agent",
     "label": "仕上げエージェント",
     "role": "finisher",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "finisher_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "finisher_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "skip_batch",
     "kind": "function",
     "label": "束を飛ばす",
     "role": null,
     "function": "skip_batch",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "finish_checks",
     "kind": "function",
     "label": "機械の検査",
     "role": null,
     "function": "finish_checks",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "write_report",
     "kind": "function",
     "label": "報告を作る",
     "role": null,
     "function": "write_report",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "finished",
     "kind": "end",
     "label": "仕上げた（修正のフェーズへ）",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "not_ready",
     "kind": "end",
     "label": "まだ仕上げられない",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "load_finish",
     "on": "ready",
     "when": null,
     "target": "pick_group",
     "label": ""
    },
    {
     "source": "load_finish",
     "on": "missing",
     "when": null,
     "target": "not_ready",
     "label": ""
    },
    {
     "source": "pick_group",
     "on": "found",
     "when": null,
     "target": "part_reviewer",
     "label": ""
    },
    {
     "source": "pick_group",
     "on": "none_left",
     "when": null,
     "target": "cross_reviewer",
     "label": ""
    },
    {
     "source": "part_reviewer",
     "on": "done",
     "when": null,
     "target": "has_figures",
     "label": ""
    },
    {
     "source": "part_reviewer",
     "on": "violated",
     "when": null,
     "target": "part_give_up",
     "label": ""
    },
    {
     "source": "part_reviewer",
     "on": "error",
     "when": null,
     "target": "part_error",
     "label": ""
    },
    {
     "source": "part_error",
     "on": "retry",
     "when": null,
     "target": "part_reviewer",
     "label": ""
    },
    {
     "source": "part_error",
     "on": "give_up",
     "when": null,
     "target": "part_give_up",
     "label": ""
    },
    {
     "source": "part_give_up",
     "on": "set",
     "when": null,
     "target": "has_figures",
     "label": ""
    },
    {
     "source": "has_figures",
     "on": "yes",
     "when": null,
     "target": "figure_reviewer",
     "label": ""
    },
    {
     "source": "has_figures",
     "on": "no",
     "when": null,
     "target": "next_group",
     "label": ""
    },
    {
     "source": "figure_reviewer",
     "on": "done",
     "when": null,
     "target": "next_group",
     "label": ""
    },
    {
     "source": "figure_reviewer",
     "on": "violated",
     "when": null,
     "target": "figure_give_up",
     "label": ""
    },
    {
     "source": "figure_reviewer",
     "on": "error",
     "when": null,
     "target": "figure_error",
     "label": ""
    },
    {
     "source": "figure_error",
     "on": "retry",
     "when": null,
     "target": "figure_reviewer",
     "label": ""
    },
    {
     "source": "figure_error",
     "on": "give_up",
     "when": null,
     "target": "figure_give_up",
     "label": ""
    },
    {
     "source": "figure_give_up",
     "on": "set",
     "when": null,
     "target": "next_group",
     "label": ""
    },
    {
     "source": "next_group",
     "on": "ready",
     "when": null,
     "target": "pick_group",
     "label": ""
    },
    {
     "source": "cross_reviewer",
     "on": "done",
     "when": null,
     "target": "merge_findings",
     "label": ""
    },
    {
     "source": "cross_reviewer",
     "on": "violated",
     "when": null,
     "target": "cross_give_up",
     "label": ""
    },
    {
     "source": "cross_reviewer",
     "on": "error",
     "when": null,
     "target": "cross_error",
     "label": ""
    },
    {
     "source": "cross_error",
     "on": "retry",
     "when": null,
     "target": "cross_reviewer",
     "label": ""
    },
    {
     "source": "cross_error",
     "on": "give_up",
     "when": null,
     "target": "cross_give_up",
     "label": ""
    },
    {
     "source": "cross_give_up",
     "on": "set",
     "when": null,
     "target": "merge_findings",
     "label": ""
    },
    {
     "source": "merge_findings",
     "on": "has_fixes",
     "when": null,
     "target": "pick_batch",
     "label": ""
    },
    {
     "source": "merge_findings",
     "on": "no_fixes",
     "when": null,
     "target": "finish_checks",
     "label": ""
    },
    {
     "source": "pick_batch",
     "on": "found",
     "when": null,
     "target": "finisher",
     "label": ""
    },
    {
     "source": "pick_batch",
     "on": "none_left",
     "when": null,
     "target": "finish_checks",
     "label": ""
    },
    {
     "source": "finisher",
     "on": "done",
     "when": null,
     "target": "pick_batch",
     "label": ""
    },
    {
     "source": "finisher",
     "on": "violated",
     "when": null,
     "target": "skip_batch",
     "label": ""
    },
    {
     "source": "finisher",
     "on": "error",
     "when": null,
     "target": "finisher_error",
     "label": ""
    },
    {
     "source": "finisher_error",
     "on": "retry",
     "when": null,
     "target": "finisher",
     "label": ""
    },
    {
     "source": "finisher_error",
     "on": "give_up",
     "when": null,
     "target": "skip_batch",
     "label": ""
    },
    {
     "source": "skip_batch",
     "on": "set",
     "when": null,
     "target": "pick_batch",
     "label": ""
    },
    {
     "source": "finish_checks",
     "on": "ready",
     "when": null,
     "target": "write_report",
     "label": ""
    },
    {
     "source": "write_report",
     "on": "ready",
     "when": null,
     "target": "finished",
     "label": ""
    }
   ]
  },
  {
   "name": "revision",
   "version": "3",
   "label": "項目の試行",
   "entry": "prepare_round",
   "nodes": [
    {
     "id": "prepare_round",
     "kind": "function",
     "label": "周を始める",
     "role": null,
     "function": "prepare_revision_round",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "fixer",
     "kind": "agent",
     "label": "直す",
     "role": "fixer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "prepare_review",
     "kind": "function",
     "label": "差分と書き出し",
     "role": null,
     "function": "prepare_revision_review",
     "subgraph": null,
     "outcomes": [
      "ready"
     ]
    },
    {
     "id": "content_reviewer",
     "kind": "agent",
     "label": "内容の検査",
     "role": "revision_content_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "citation_reviewer",
     "kind": "agent",
     "label": "出典の検査",
     "role": "revision_citation_reviewer",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "gate",
     "kind": "function",
     "label": "関門",
     "role": null,
     "function": "revision_gate",
     "subgraph": null,
     "outcomes": [
      "passed",
      "failed"
     ]
    },
    {
     "id": "mark_invalid",
     "kind": "function",
     "label": "無効にする",
     "role": null,
     "function": "revision_mark_invalid",
     "subgraph": null,
     "outcomes": [
      "set"
     ]
    },
    {
     "id": "fixer_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "fixer_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "content_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "revision_content_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "citation_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "revision_citation_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "passed",
     "kind": "end",
     "label": "直った",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "failed",
     "kind": "end",
     "label": "直らなかった",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "prepare_round",
     "on": "ready",
     "when": null,
     "target": "fixer",
     "label": ""
    },
    {
     "source": "fixer",
     "on": "done",
     "when": null,
     "target": "prepare_review",
     "label": ""
    },
    {
     "source": "fixer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "fixer",
     "on": "error",
     "when": null,
     "target": "fixer_error",
     "label": ""
    },
    {
     "source": "fixer_error",
     "on": "retry",
     "when": null,
     "target": "fixer",
     "label": ""
    },
    {
     "source": "fixer_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "prepare_review",
     "on": "ready",
     "when": null,
     "target": "content_reviewer",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "done",
     "when": null,
     "target": "citation_reviewer",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "content_reviewer",
     "on": "error",
     "when": null,
     "target": "content_error",
     "label": ""
    },
    {
     "source": "content_error",
     "on": "retry",
     "when": null,
     "target": "content_reviewer",
     "label": ""
    },
    {
     "source": "content_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "done",
     "when": null,
     "target": "gate",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "violated",
     "when": null,
     "target": "mark_invalid",
     "label": ""
    },
    {
     "source": "citation_reviewer",
     "on": "error",
     "when": null,
     "target": "citation_error",
     "label": ""
    },
    {
     "source": "citation_error",
     "on": "retry",
     "when": null,
     "target": "citation_reviewer",
     "label": ""
    },
    {
     "source": "citation_error",
     "on": "give_up",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "gate",
     "on": "passed",
     "when": null,
     "target": "passed",
     "label": ""
    },
    {
     "source": "gate",
     "on": "failed",
     "when": "rounds_left",
     "target": "prepare_round",
     "label": "次の周"
    },
    {
     "source": "gate",
     "on": "failed",
     "when": null,
     "target": "failed",
     "label": ""
    },
    {
     "source": "mark_invalid",
     "on": "set",
     "when": null,
     "target": "failed",
     "label": ""
    }
   ]
  },
  {
   "name": "revise",
   "version": "3",
   "label": "修正",
   "entry": "load_revisions",
   "nodes": [
    {
     "id": "load_revisions",
     "kind": "function",
     "label": "修正項目を読む",
     "role": null,
     "function": "load_revisions",
     "subgraph": null,
     "outcomes": [
      "ready",
      "missing"
     ]
    },
    {
     "id": "pick_judge_batch",
     "kind": "function",
     "label": "振り分ける束",
     "role": null,
     "function": "pick_judge_batch",
     "subgraph": null,
     "outcomes": [
      "found",
      "none_left"
     ]
    },
    {
     "id": "judge",
     "kind": "agent",
     "label": "振り分け",
     "role": "revision_judge",
     "function": null,
     "subgraph": null,
     "outcomes": [
      "done",
      "error",
      "violated"
     ]
    },
    {
     "id": "judge_error",
     "kind": "function",
     "label": "試し直す",
     "role": null,
     "function": "judge_error",
     "subgraph": null,
     "outcomes": [
      "retry",
      "give_up"
     ]
    },
    {
     "id": "skip_judging",
     "kind": "function",
     "label": "振り分けを止める",
     "role": null,
     "function": "skip_judging",
     "subgraph": null,
     "outcomes": [
      "skipped"
     ]
    },
    {
     "id": "pick_revision",
     "kind": "function",
     "label": "次の項目",
     "role": null,
     "function": "pick_revision",
     "subgraph": null,
     "outcomes": [
      "found",
      "rewrite",
      "none_left"
     ]
    },
    {
     "id": "chapter_rewrite",
     "kind": "subgraph",
     "label": "章を書き直す（章の試行）",
     "role": null,
     "function": null,
     "subgraph": "chapter",
     "outcomes": [
      "passed",
      "failed"
     ]
    },
    {
     "id": "record_rewritten",
     "kind": "function",
     "label": "書き直したを記録",
     "role": null,
     "function": "record_rewritten",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "record_unrewritten",
     "kind": "function",
     "label": "書き直せなかったを記録",
     "role": null,
     "function": "record_unrewritten",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "revision_attempt",
     "kind": "subgraph",
     "label": "項目の試行",
     "role": null,
     "function": null,
     "subgraph": "revision",
     "outcomes": [
      "passed",
      "failed"
     ]
    },
    {
     "id": "record_fixed",
     "kind": "function",
     "label": "直したを記録",
     "role": null,
     "function": "record_fixed",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "record_unfixed",
     "kind": "function",
     "label": "直らなかったを記録",
     "role": null,
     "function": "record_unfixed",
     "subgraph": null,
     "outcomes": [
      "recorded"
     ]
    },
    {
     "id": "summarize",
     "kind": "function",
     "label": "まとめる",
     "role": null,
     "function": "summarize_revisions",
     "subgraph": null,
     "outcomes": [
      "all_fixed",
      "some_set_aside"
     ]
    },
    {
     "id": "fixed",
     "kind": "end",
     "label": "採用した項目をすべて直した",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "set_aside",
     "kind": "end",
     "label": "要確認の項目がある",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    },
    {
     "id": "no_design",
     "kind": "end",
     "label": "設計書がない",
     "role": null,
     "function": null,
     "subgraph": null,
     "outcomes": []
    }
   ],
   "edges": [
    {
     "source": "load_revisions",
     "on": "ready",
     "when": null,
     "target": "pick_judge_batch",
     "label": ""
    },
    {
     "source": "pick_judge_batch",
     "on": "found",
     "when": null,
     "target": "judge",
     "label": ""
    },
    {
     "source": "pick_judge_batch",
     "on": "none_left",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "judge",
     "on": "done",
     "when": null,
     "target": "pick_judge_batch",
     "label": ""
    },
    {
     "source": "judge",
     "on": "violated",
     "when": null,
     "target": "skip_judging",
     "label": ""
    },
    {
     "source": "judge",
     "on": "error",
     "when": null,
     "target": "judge_error",
     "label": ""
    },
    {
     "source": "judge_error",
     "on": "retry",
     "when": null,
     "target": "judge",
     "label": ""
    },
    {
     "source": "judge_error",
     "on": "give_up",
     "when": null,
     "target": "skip_judging",
     "label": ""
    },
    {
     "source": "skip_judging",
     "on": "skipped",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "load_revisions",
     "on": "missing",
     "when": null,
     "target": "no_design",
     "label": ""
    },
    {
     "source": "pick_revision",
     "on": "found",
     "when": null,
     "target": "revision_attempt",
     "label": ""
    },
    {
     "source": "pick_revision",
     "on": "rewrite",
     "when": null,
     "target": "chapter_rewrite",
     "label": ""
    },
    {
     "source": "chapter_rewrite",
     "on": "passed",
     "when": null,
     "target": "record_rewritten",
     "label": ""
    },
    {
     "source": "chapter_rewrite",
     "on": "failed",
     "when": null,
     "target": "record_unrewritten",
     "label": ""
    },
    {
     "source": "record_rewritten",
     "on": "recorded",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "record_unrewritten",
     "on": "recorded",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "pick_revision",
     "on": "none_left",
     "when": null,
     "target": "summarize",
     "label": ""
    },
    {
     "source": "revision_attempt",
     "on": "passed",
     "when": null,
     "target": "record_fixed",
     "label": ""
    },
    {
     "source": "revision_attempt",
     "on": "failed",
     "when": null,
     "target": "record_unfixed",
     "label": ""
    },
    {
     "source": "record_fixed",
     "on": "recorded",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "record_unfixed",
     "on": "recorded",
     "when": null,
     "target": "pick_revision",
     "label": ""
    },
    {
     "source": "summarize",
     "on": "all_fixed",
     "when": null,
     "target": "fixed",
     "label": ""
    },
    {
     "source": "summarize",
     "on": "some_set_aside",
     "when": null,
     "target": "set_aside",
     "label": ""
    }
   ]
  }
 ],
 "roles": [
  {
   "name": "planner_outline",
   "model": "claude-opus-5-5",
   "tools": [
    "WebSearch",
    "WebFetch"
   ],
   "structured": true
  },
  {
   "name": "planner_detail",
   "model": "claude-opus-5-5",
   "tools": [
    "WebSearch",
    "WebFetch"
   ],
   "structured": true
  },
  {
   "name": "plan_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "WebSearch",
    "WebFetch"
   ],
   "structured": true
  },
  {
   "name": "writer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "WebFetch",
    "WebSearch",
    "Bash(textbook chapter)"
   ],
   "structured": true
  },
  {
   "name": "content_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep"
   ],
   "structured": true
  },
  {
   "name": "citation_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "WebFetch",
    "WebSearch"
   ],
   "structured": true
  },
  {
   "name": "code_verifier",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "Bash"
   ],
   "structured": true
  },
  {
   "name": "part_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep"
   ],
   "structured": true
  },
  {
   "name": "figure_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep"
   ],
   "structured": true
  },
  {
   "name": "cross_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep"
   ],
   "structured": true
  },
  {
   "name": "finisher",
   "model": "claude-sonnet-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "WebFetch",
    "WebSearch",
    "Bash(textbook chapter)"
   ],
   "structured": true
  },
  {
   "name": "revision_judge",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "WebFetch",
    "WebSearch"
   ],
   "structured": true
  },
  {
   "name": "fixer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "Write",
    "Edit",
    "WebFetch",
    "WebSearch",
    "Bash(textbook chapter)"
   ],
   "structured": true
  },
  {
   "name": "revision_content_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep"
   ],
   "structured": true
  },
  {
   "name": "revision_citation_reviewer",
   "model": "claude-opus-5-5",
   "tools": [
    "Read",
    "Glob",
    "Grep",
    "WebFetch",
    "WebSearch"
   ],
   "structured": true
  }
 ],
 "api": [
  {
   "method": "DELETE",
   "path": "/api/v1/agent-login",
   "router": "login",
   "function": "clear_agent_login",
   "protected": true,
   "summary": "Clear Agent Login",
   "description": ""
  },
  {
   "method": "GET",
   "path": "/api/v1/agent-login",
   "router": "login",
   "function": "get_agent_login",
   "protected": false,
   "summary": "Get Agent Login",
   "description": ""
  },
  {
   "method": "PUT",
   "path": "/api/v1/agent-login",
   "router": "login",
   "function": "save_agent_login",
   "protected": true,
   "summary": "Save Agent Login",
   "description": "トークンを確かめて保存する。空白が入っている・API キーなら 400。"
  },
  {
   "method": "POST",
   "path": "/api/v1/agent-login:verify",
   "router": "login",
   "function": "verify_agent_login",
   "protected": true,
   "summary": "Verify Agent Login",
   "description": "保存したトークンで、軽いモデルにごく短い問い合わせを 1 回して確かめる。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books",
   "router": "books",
   "function": "list_books",
   "protected": false,
   "summary": "List Books",
   "description": "本の一覧（新しく作った順）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books",
   "router": "books",
   "function": "create_book",
   "protected": true,
   "summary": "Create Book",
   "description": "新しい本。slug は公開用の名前（英語）で、控えのリポジトリ book-<slug> も作る（#100）。"
  },
  {
   "method": "DELETE",
   "path": "/api/v1/books/{book_id}",
   "router": "books",
   "function": "delete_book",
   "protected": true,
   "summary": "Delete Book",
   "description": "本のフォルダを、消さずに books/.trash/ に移す。動いている本は 409 で断る。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}",
   "router": "books",
   "function": "book_detail",
   "protected": false,
   "summary": "Book Detail",
   "description": ""
  },
  {
   "method": "PATCH",
   "path": "/api/v1/books/{book_id}",
   "router": "books",
   "function": "update_book",
   "protected": true,
   "summary": "Update Book",
   "description": "画面に出す名前を変える（#72）。ID（フォルダ名）・URL・サイトの題は変えない。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/backup",
   "router": "versions",
   "function": "get_backup",
   "protected": false,
   "summary": "Get Backup",
   "description": "控えの先と、送った状態。"
  },
  {
   "method": "PUT",
   "path": "/api/v1/books/{book_id}/backup",
   "router": "versions",
   "function": "set_backup",
   "protected": true,
   "summary": "Set Backup",
   "description": "控えを送る先を決め、すぐに送る（空なら送るのをやめる）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/backup:create-repository",
   "router": "versions",
   "function": "create_backup_repository",
   "protected": true,
   "summary": "Create Backup Repository",
   "description": "book-<公開用の名前> の非公開リポジトリを GitHub に作り、控えの先にして送る（#100）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/backup:push",
   "router": "versions",
   "function": "push_backup",
   "protected": true,
   "summary": "Push Backup",
   "description": "まだ送っていない記録を控えに送る（202 と仕事。#269）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/chapters",
   "router": "chapters",
   "function": "list_chapters",
   "protected": false,
   "summary": "List Chapters",
   "description": "章の一覧（設計書の並び順）。数（counts）は絞り込みによらず本の全部。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/chapters/{chapter_id}",
   "router": "chapters",
   "function": "get_chapter",
   "protected": false,
   "summary": "Get Chapter",
   "description": "章 1 つ：今の様子・周ごとの判定・この章の修正項目。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/chat",
   "router": "chat",
   "function": "get_chat",
   "protected": false,
   "summary": "Get Chat",
   "description": "会話と、考えている途中か。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/chat/messages",
   "router": "chat",
   "function": "send_chat_message",
   "protected": true,
   "summary": "Send Chat Message",
   "description": "発言（または聞き返しへの答え）を送り、エージェントのターンを仕事として裏で始める（202 と"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/chat/proposals/{proposal_id}:accept",
   "router": "chat",
   "function": "accept_chat_proposal",
   "protected": true,
   "summary": "Accept Chat Proposal",
   "description": "修正項目の案を、採用の修正項目にする（やり直し・見送りの案は、今ある修正項目を変える）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/deployments",
   "router": "publish",
   "function": "get_deployments",
   "protected": false,
   "summary": "Get Deployments",
   "description": "本の公開の先ごとに今出ているものと、戻せるリリース、配布の記録（#319）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/documents",
   "router": "books",
   "function": "documents",
   "protected": false,
   "summary": "Documents",
   "description": "計画の文書：設計書・決めきれなかったこと・計画レビュー（あるものだけ）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/evaluations",
   "router": "evaluations",
   "function": "get_evaluations",
   "protected": false,
   "summary": "Get Evaluations",
   "description": "残してある採点のうち、物差しごとにいちばん新しい 1 回と、LLM の採点の仕事の様子。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/evaluations/trend",
   "router": "evaluations",
   "function": "get_score_trend",
   "protected": false,
   "summary": "Get Score Trend",
   "description": "残してある採点を、採点の 1 回 × 物差しの項目ごとにまとめた点の推移（終えた順。#506）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/finish",
   "router": "finish",
   "function": "get_finish",
   "protected": false,
   "summary": "Get Finish",
   "description": "仕上げの状態と報告（まだ仕上げていなければ state は空、report は null）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/intake",
   "router": "intake",
   "function": "get_intake",
   "protected": false,
   "summary": "Get Intake",
   "description": "要件定義の今の状態。ETag は下書きの印。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/intake/change:assess",
   "router": "intake",
   "function": "assess_again",
   "protected": true,
   "summary": "Assess Again",
   "description": "見積もりに失敗したとき、もう一度見積もる（仕事を返す）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/intake/change:decide",
   "router": "intake",
   "function": "decide",
   "protected": true,
   "summary": "Decide",
   "description": "人の選択。計画からやり直すなら、計画の新しい実行を始める。"
  },
  {
   "method": "PUT",
   "path": "/api/v1/books/{book_id}/intake/draft",
   "router": "intake",
   "function": "edit_draft",
   "protected": true,
   "summary": "Edit Draft",
   "description": "人が下書きを直す。分野の要件書の形にない項目は捨てる。"
  },
  {
   "method": "DELETE",
   "path": "/api/v1/books/{book_id}/intake/resources/{name}",
   "router": "intake",
   "function": "remove_resource",
   "protected": true,
   "summary": "Remove Resource",
   "description": ""
  },
  {
   "method": "PUT",
   "path": "/api/v1/books/{book_id}/intake/resources/{name}",
   "router": "intake",
   "function": "place_resource",
   "protected": true,
   "summary": "Place Resource",
   "description": "資料を置く（#71）。中身はそのまま送る（multipart にしない）。同じ名前なら置き換える。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/intake/turns",
   "router": "intake",
   "function": "answer",
   "protected": true,
   "summary": "Answer",
   "description": "人の番を送り、エージェントの次のターンを仕事として裏で始める（終わりは仕事で見る）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/intake:commit",
   "router": "intake",
   "function": "commit",
   "protected": true,
   "summary": "Commit",
   "description": "読んだときの下書きを、要件書の新しいバージョンとして確定する。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/ledger/entries",
   "router": "ledger",
   "function": "list_ledger_entries",
   "protected": false,
   "summary": "List Ledger Entries",
   "description": "決めごとの一覧（番号の順。却下も含む）。数（counts）は区切りによらず台帳の全部。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/ledger/entries/{entry_id}",
   "router": "ledger",
   "function": "get_ledger_entry",
   "protected": false,
   "summary": "Get Ledger Entry",
   "description": ""
  },
  {
   "method": "PATCH",
   "path": "/api/v1/books/{book_id}/ledger/entries/{entry_id}",
   "router": "ledger",
   "function": "update_ledger_entry",
   "protected": true,
   "summary": "Update Ledger Entry",
   "description": "候補を承認する前に直す（広すぎる「使ってはいけない言い方」を削るなど）。決定は 400。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/ledger/entries/{entry_id}:approve",
   "router": "ledger",
   "function": "approve_ledger_entry",
   "protected": true,
   "summary": "Approve Ledger Entry",
   "description": "候補を決定にする。本文がその決めごとに反していれば、直す修正項目（採用）を足す。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/ledger/entries/{entry_id}:reject",
   "router": "ledger",
   "function": "reject_ledger_entry",
   "protected": true,
   "summary": "Reject Ledger Entry",
   "description": "候補を却下する（同じ候補をまた足さないために残す）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/ledger/entries/{entry_id}:replace-value",
   "router": "ledger",
   "function": "replace_ledger_value",
   "protected": true,
   "summary": "Replace Ledger Value",
   "description": "決定の値を差し替え、本文全体をそろえる修正項目（採用）を足す（#58）。候補は 400。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/ledger:approve-all",
   "router": "ledger",
   "function": "approve_all_ledger_entries",
   "protected": true,
   "summary": "Approve All Ledger Entries",
   "description": "残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/ledger:triage",
   "router": "ledger",
   "function": "triage_ledger",
   "protected": true,
   "summary": "Triage Ledger",
   "description": "候補を振り分け直す（多数派に合うものは承認し、重複・正反対は却下する）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/links",
   "router": "links",
   "function": "get_book_links",
   "protected": false,
   "summary": "Get Book Links",
   "description": "本 1 冊の、見に行ったリンク（URL か検索語ごと。新しく見に行った順）と、結果・役ごとの数。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/loop",
   "router": "books",
   "function": "get_loop",
   "protected": false,
   "summary": "Get Loop",
   "description": "動かしたいか・動いているか・見ているフェーズと次のフェーズ。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/loop:restart",
   "router": "books",
   "function": "restart_loop",
   "protected": true,
   "summary": "Restart Loop",
   "description": "道具を更新したあと、動いているループを新しいコードで続きから動かす。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/loop:start",
   "router": "books",
   "function": "start_loop",
   "protected": true,
   "summary": "Start Loop",
   "description": "ループを動かす。fresh なら最初から（続きからなら {} を送る）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/loop:stop",
   "router": "books",
   "function": "stop_loop",
   "protected": true,
   "summary": "Stop Loop",
   "description": ""
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/publish-conditions",
   "router": "evaluations",
   "function": "get_publish_conditions",
   "protected": false,
   "summary": "Get Publish Conditions",
   "description": "「公開」で上げるもの（テスト公開に今出ているもの）の条件（#321）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/requirements",
   "router": "intake",
   "function": "list_requirements_versions",
   "protected": false,
   "summary": "List Requirements Versions",
   "description": "確定した要件書のバージョン（新しい順）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/requirements/{number}",
   "router": "intake",
   "function": "get_requirements_version",
   "protected": false,
   "summary": "Get Requirements Version",
   "description": ""
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/revisions",
   "router": "revisions",
   "function": "list_revisions",
   "protected": false,
   "summary": "List Revisions",
   "description": "修正項目の一覧（古い順）。数（counts）と選べるページ（pages）は、区切りによらず本の全部。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/revisions",
   "router": "revisions",
   "function": "add_revision",
   "protected": true,
   "summary": "Add Revision",
   "description": "画面で人が足す修正項目（はじめから採用）。知らないページ・選び方の誤りは 400。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/revisions/{item_id}",
   "router": "revisions",
   "function": "get_revision",
   "protected": false,
   "summary": "Get Revision",
   "description": ""
  },
  {
   "method": "PATCH",
   "path": "/api/v1/books/{book_id}/revisions/{item_id}",
   "router": "revisions",
   "function": "update_revision",
   "protected": true,
   "summary": "Update Revision",
   "description": "送った項目だけを変える：ページ・場所・頼み方を書き直し、状態を移す（採用・見送り・候補に戻す。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}/revisions:import-checks",
   "router": "revisions",
   "function": "import_check_revisions",
   "protected": true,
   "summary": "Import Check Revisions",
   "description": "機械の検査（原稿と参考文献だけで確かめられるもの）の誤りを、採用の修正項目として足す。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/runs",
   "router": "runs",
   "function": "list_runs",
   "protected": false,
   "summary": "List Runs",
   "description": "実行の一覧（新しく始めた順）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/runs/{run_id}",
   "router": "runs",
   "function": "run_detail",
   "protected": false,
   "summary": "Run Detail",
   "description": "実行の概要：記録・グラフと役・今の位置・開いているスパン・フェーズの表。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/runs/{run_id}/metrics",
   "router": "runs",
   "function": "run_metrics",
   "protected": false,
   "summary": "Run Metrics",
   "description": "スパンから集計した数（時間・トークン・額・合格までの周の数など）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/runs/{run_id}/sessions/{log_name}",
   "router": "runs",
   "function": "session_log",
   "protected": false,
   "summary": "Session Log",
   "description": "エージェントのセッションの生ログ（スパンの graphloop.session_log が指すファイル）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/runs/{run_id}/spans",
   "router": "runs",
   "function": "run_spans",
   "protected": false,
   "summary": "Run Spans",
   "description": "スパン（記録した順）。続きは next_cursor から読む。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/settings",
   "router": "books",
   "function": "get_book_settings",
   "protected": false,
   "summary": "Get Book Settings",
   "description": ""
  },
  {
   "method": "PATCH",
   "path": "/api/v1/books/{book_id}/settings",
   "router": "books",
   "function": "update_book_settings",
   "protected": true,
   "summary": "Update Book Settings",
   "description": "送った設定だけを変える（全部を確かめてから 1 回で書く）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/traces",
   "router": "traces",
   "function": "list_traces",
   "protected": false,
   "summary": "List Traces",
   "description": "本 1 冊の仕事の単位（章の 1 試行・修正項目の 1 試行）。新しく始めた順。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/traces/{trace_id}",
   "router": "traces",
   "function": "get_trace",
   "protected": false,
   "summary": "Get Trace",
   "description": "仕事の単位 1 つ：要約・スパン・章の試行なら周ごとの判定。trace_id は一覧の id。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions",
   "router": "versions",
   "function": "list_versions",
   "protected": false,
   "summary": "List Versions",
   "description": "記録の一覧（新しい順）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions/{book_version}/changes",
   "router": "versions",
   "function": "list_version_changes",
   "protected": false,
   "summary": "List Version Changes",
   "description": "記録 1 件で変わったもの（ひとつ前の記録と比べて本文が変わった章。#239）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions/{book_version}/chapters",
   "router": "versions",
   "function": "list_version_chapters",
   "protected": false,
   "summary": "List Version Chapters",
   "description": "本のバージョンの章の並び（約束 4）。同じバージョンなら、いつ読んでも同じものが返る。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}",
   "router": "versions",
   "function": "get_version_chapter",
   "protected": false,
   "summary": "Get Version Chapter",
   "description": "本のバージョンの章 1 つの本文（約束 4）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}/diff",
   "router": "versions",
   "function": "get_version_chapter_diff",
   "protected": false,
   "summary": "Get Version Chapter Diff",
   "description": "記録 1 件での章 1 つの本文の差分（段落・見出しなどのまとまりごと。#239）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/books/{book_id}/versions/{book_version}/progress",
   "router": "versions",
   "function": "get_version_progress",
   "protected": false,
   "summary": "Get Version Progress",
   "description": "本のバージョンの進み具合（約束 4。関門を通った章・脇に置いた章・仕上げ。#321）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}:change-id",
   "router": "books",
   "function": "change_book_id",
   "protected": true,
   "summary": "Change Book Id",
   "description": "本の ID（books/ の下のフォルダ名）を英語の名前に移す（#207）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}:evaluate",
   "router": "evaluations",
   "function": "evaluate_book",
   "protected": true,
   "summary": "Evaluate Book",
   "description": "公開の先に今出ている本のバージョンを、機械の採点役で章ごとに採点する。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}:evaluate-with-llm",
   "router": "evaluations",
   "function": "evaluate_book_with_llm",
   "protected": true,
   "summary": "Evaluate Book With Llm",
   "description": "公開の先に今出ている本を、LLM の採点役で章ごとに採点する仕事を始める（202）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}:publish",
   "router": "publish",
   "function": "publish_book",
   "protected": true,
   "summary": "Publish Book",
   "description": "テスト公開（preview ブランチ）か公開（main ブランチ）を始める（202 と仕事）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/books/{book_id}:rollback",
   "router": "publish",
   "function": "roll_back_book",
   "protected": true,
   "summary": "Roll Back Book",
   "description": "前にその公開の先に出したリリースを、作り直さずにもう一度出す（202 と仕事。#319・#269）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/events",
   "router": "events",
   "function": "list_events",
   "protected": false,
   "summary": "List Events",
   "description": "変化のイベント。受けた側は、知らせが来た資源を GET で読み直す。"
  },
  {
   "method": "GET",
   "path": "/api/v1/experiment-models",
   "router": "experiments",
   "function": "experiment_models",
   "protected": false,
   "summary": "Experiment Models",
   "description": "認証済みの候補、対応する役と既定の構成。"
  },
  {
   "method": "POST",
   "path": "/api/v1/experiments",
   "router": "experiments",
   "function": "start_experiment",
   "protected": true,
   "summary": "Start Experiment",
   "description": "問題のセットから、組み合わせごとに copies 冊の実験の本を作り、要件書を確定する。"
  },
  {
   "method": "GET",
   "path": "/api/v1/experiments/{problem_set}/comparison",
   "router": "experiments",
   "function": "compare_experiment",
   "protected": false,
   "summary": "Compare Experiment",
   "description": "問題のセットの実験の本を、1 冊ずつと、モデルの組み合わせごとに並べて比べる（#524）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/experiments/{problem_set}:evaluate",
   "router": "experiments",
   "function": "evaluate_experiment",
   "protected": true,
   "summary": "Evaluate Experiment",
   "description": "問題のセットの実験の本を、それぞれ最新の記録のバージョンで、機械の採点役で採点する（#536）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/experiments/{problem_set}:evaluate-with-llm",
   "router": "experiments",
   "function": "evaluate_experiment_with_llm",
   "protected": true,
   "summary": "Evaluate Experiment With Llm",
   "description": "問題のセットの実験の本ごとに、LLM の採点の仕事を始める（202。利用枠を使う）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/health",
   "router": "books",
   "function": "health",
   "protected": false,
   "summary": "Health",
   "description": "生きているか（鍵なしで読める）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/jobs",
   "router": "jobs",
   "function": "list_jobs",
   "protected": false,
   "summary": "List Jobs",
   "description": "仕事（新しく受け付けた順）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/jobs/{job_id}",
   "router": "",
   "function": "",
   "protected": false,
   "summary": "Get Job",
   "description": ""
  },
  {
   "method": "POST",
   "path": "/api/v1/jobs/{job_id}:cancel",
   "router": "",
   "function": "",
   "protected": true,
   "summary": "Cancel Job",
   "description": ""
  },
  {
   "method": "GET",
   "path": "/api/v1/links",
   "router": "links",
   "function": "get_library_links",
   "protected": false,
   "summary": "Get Library Links",
   "description": "すべての本をまたいだ一覧。URL ごとに、使った本を並べる。"
  },
  {
   "method": "GET",
   "path": "/api/v1/problem-sets",
   "router": "experiments",
   "function": "list_problem_sets",
   "protected": false,
   "summary": "List Problem Sets",
   "description": "道具に同梱した問題のセット（モデルを比べるための決まった要件書）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/publish-settings",
   "router": "publish",
   "function": "get_publish_settings",
   "protected": false,
   "summary": "Get Publish Settings",
   "description": "公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（全部の本で共通）。"
  },
  {
   "method": "PUT",
   "path": "/api/v1/publish-settings",
   "router": "publish",
   "function": "save_publish_settings",
   "protected": true,
   "summary": "Save Publish Settings",
   "description": "公開の設定を丸ごと置き換える。"
  },
  {
   "method": "GET",
   "path": "/api/v1/requirements",
   "router": "intake",
   "function": "list_book_requirements",
   "protected": false,
   "summary": "List Book Requirements",
   "description": "確定した要件書がある本ごとの、いちばん新しいバージョン（作り物の本は除く）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/server",
   "router": "books",
   "function": "server",
   "protected": false,
   "summary": "Server",
   "description": "サーバーの様子。code_outdated なら、画面の上に起こし直すよう知らせる。worker_running が"
  },
  {
   "method": "DELETE",
   "path": "/api/v1/session",
   "router": "session",
   "function": "delete_session",
   "protected": true,
   "summary": "Delete Session",
   "description": "画面のログアウト（セッションを消し、クッキーも消す）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/session",
   "router": "session",
   "function": "get_session",
   "protected": false,
   "summary": "Get Session",
   "description": "今の要求がだれか（画面は、これで admin の操作を出すかを決める）。"
  },
  {
   "method": "POST",
   "path": "/api/v1/session:local",
   "router": "session",
   "function": "create_local_session",
   "protected": true,
   "summary": "Create Local Session",
   "description": "この Mac の上の画面のログイン：提供元を通さずにクッキーを受け取る。外からは 403。"
  },
  {
   "method": "GET",
   "path": "/api/v1/status",
   "router": "status",
   "function": "get_status",
   "protected": false,
   "summary": "Get Status",
   "description": "全部の本の状態（新しく作った順）。あなたの番の数は全部の本で数える。"
  },
  {
   "method": "GET",
   "path": "/api/v1/traces",
   "router": "traces",
   "function": "list_library_traces",
   "protected": false,
   "summary": "List Library Traces",
   "description": "全部の本の仕事の単位。新しく始めた順（#380）。"
  },
  {
   "method": "GET",
   "path": "/api/v1/usage/daily",
   "router": "usage",
   "function": "get_daily_usage",
   "protected": false,
   "summary": "Get Daily Usage",
   "description": "日ごと・本ごとのエージェントの費用とトークン（実行と、チャットなどの仕事の両方）。"
  }
 ],
 "reference": {
  "openapi": {
   "components": {
    "schemas": {
     "Activity": {
      "additionalProperties": false,
      "description": "考えている最中のエージェントが、何をしているか（新しいものから数件）。",
      "properties": {
       "count": {
        "description": "このターンで呼んだ道具の数",
        "title": "Count",
        "type": "integer"
       },
       "started_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Started At"
       },
       "steps": {
        "items": {
         "$ref": "#/components/schemas/ActivityStep"
        },
        "title": "Steps",
        "type": "array"
       }
      },
      "required": [
       "started_at",
       "steps",
       "count"
      ],
      "title": "Activity",
      "type": "object"
     },
     "ActivityStep": {
      "additionalProperties": false,
      "properties": {
       "time": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "エージェントが道具を呼んだ時刻（ISO 8601）",
        "title": "Time"
       },
       "what": {
        "description": "何をしたか（検索：… など）",
        "title": "What",
        "type": "string"
       },
       "who": {
        "description": "呼んだ役（要件定義・調査 など）",
        "title": "Who",
        "type": "string"
       }
      },
      "required": [
       "time",
       "who",
       "what"
      ],
      "title": "ActivityStep",
      "type": "object"
     },
     "AgentLoginStatus": {
      "additionalProperties": false,
      "properties": {
       "check_message": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Check Message"
       },
       "check_ok": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "description": "確かめた結果（利用枠の上限で分からなければ null）",
        "title": "Check Ok"
       },
       "checked_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に確かめた時刻",
        "title": "Checked At"
       },
       "configured": {
        "description": "トークンを入れてあるか",
        "title": "Configured",
        "type": "boolean"
       },
       "expires_hint": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "切れる時期の目安（入れた日から 1 年）",
        "title": "Expires Hint"
       },
       "failed_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後にログインで失敗した時刻",
        "title": "Failed At"
       },
       "failure_message": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Failure Message"
       },
       "saved_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "トークンを入れた時刻",
        "title": "Saved At"
       },
       "state": {
        "$ref": "#/components/schemas/LoginState",
        "description": "missing：未設定、failed：切れている・使えない、renew_soon：もうすぐ切れる、ok"
       }
      },
      "required": [
       "state",
       "configured",
       "saved_at",
       "expires_hint",
       "failed_at",
       "failure_message",
       "checked_at",
       "check_ok",
       "check_message"
      ],
      "title": "AgentLoginStatus",
      "type": "object"
     },
     "AgentLoginToken": {
      "additionalProperties": false,
      "description": "入れるトークン。書き方の誤り（空・途中の空白・API キー）は 422 で、理由を detail に書く。",
      "properties": {
       "token": {
        "description": "claude setup-token で作った長期トークン（API キーは受け付けない）",
        "maxLength": 4096,
        "pattern": "^[\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]*(?!sk-ant-api)[^\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+[\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]*$",
        "title": "Token",
        "type": "string"
       }
      },
      "required": [
       "token"
      ],
      "title": "AgentLoginToken",
      "type": "object"
     },
     "AssetTask": {
      "additionalProperties": false,
      "description": "人が入手して置く素材と、置いたかどうか。",
      "properties": {
       "chapters": {
        "items": {
         "type": "string"
        },
        "title": "Chapters",
        "type": "array"
       },
       "files": {
        "title": "Files",
        "type": "string"
       },
       "folder": {
        "title": "Folder",
        "type": "string"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "placed": {
        "title": "Placed",
        "type": "boolean"
       },
       "placed_files": {
        "title": "Placed Files",
        "type": "integer"
       },
       "purpose": {
        "title": "Purpose",
        "type": "string"
       },
       "source": {
        "title": "Source",
        "type": "string"
       },
       "steps": {
        "items": {
         "type": "string"
        },
        "title": "Steps",
        "type": "array"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "id",
       "title",
       "purpose",
       "source",
       "steps",
       "files",
       "chapters",
       "folder",
       "placed",
       "placed_files"
      ],
      "title": "AssetTask",
      "type": "object"
     },
     "BackupFacts": {
      "additionalProperties": false,
      "description": "本の記録の控え（非公開の GitHub リポジトリ）の状態（#101）。",
      "properties": {
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に送れなかった理由",
        "title": "Error"
       },
       "label": {
        "title": "Label",
        "type": "string"
       },
       "last_push_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に送った時刻",
        "title": "Last Push At"
       },
       "state": {
        "description": "未設定（none）・済み（ok）・送っていない記録あり（behind）・送れなかった（error）",
        "enum": [
         "none",
         "ok",
         "behind",
         "error"
        ],
        "title": "State",
        "type": "string"
       },
       "unpushed": {
        "description": "まだ送っていない記録の数",
        "title": "Unpushed",
        "type": "integer"
       }
      },
      "required": [
       "state",
       "label",
       "last_push_at",
       "unpushed",
       "error"
      ],
      "title": "BackupFacts",
      "type": "object"
     },
     "BackupStatus": {
      "additionalProperties": false,
      "description": "控えの状態。remote_url が空なら控えを送らない（記録は手元にだけ残る）。",
      "properties": {
       "etag": {
        "description": "今の控えの先の印。PUT の If-Match に付ける",
        "title": "Etag",
        "type": "string"
       },
       "last_error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に送れなかった理由（送れたら空）",
        "title": "Last Error"
       },
       "last_push_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に送った時刻",
        "title": "Last Push At"
       },
       "pushed_commit": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後に送った記録の commit",
        "title": "Pushed Commit"
       },
       "remote_url": {
        "description": "控えを送る先",
        "title": "Remote Url",
        "type": "string"
       },
       "unpushed": {
        "description": "まだ送っていない記録の数",
        "title": "Unpushed",
        "type": "integer"
       }
      },
      "required": [
       "remote_url",
       "pushed_commit",
       "last_push_at",
       "last_error",
       "unpushed",
       "etag"
      ],
      "title": "BackupStatus",
      "type": "object"
     },
     "BackupUpdate": {
      "additionalProperties": false,
      "properties": {
       "remote_url": {
        "description": "控えを送る先（https://github.com/<持ち主>/<名前>.git など）。空にすると送るのをやめる（記録は残る）",
        "maxLength": 2048,
        "pattern": "^[\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]*(?:(?:https://|git@|ssh://|file://)[^\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]+)?[\\t\\n\\x0b\\x0c\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000]*$",
        "title": "Remote Url",
        "type": "string"
       }
      },
      "required": [
       "remote_url"
      ],
      "title": "BackupUpdate",
      "type": "object"
     },
     "BookComparison": {
      "additionalProperties": false,
      "description": "実験の本 1 冊の、進み具合・使った量・採点（最新の実験の採点）。",
      "properties": {
       "agent_errors": {
        "title": "Agent Errors",
        "type": "integer"
       },
       "agent_seconds": {
        "description": "エージェントが動いた時間の合計",
        "title": "Agent Seconds",
        "type": "number"
       },
       "attempts": {
        "description": "終えた試行の合計",
        "title": "Attempts",
        "type": "integer"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "cache_creation_tokens": {
        "title": "Cache Creation Tokens",
        "type": "integer"
       },
       "cache_read_tokens": {
        "title": "Cache Read Tokens",
        "type": "integer"
       },
       "chapters": {
        "title": "Chapters",
        "type": "integer"
       },
       "configuration": {
        "title": "Configuration",
        "type": "string"
       },
       "cost_usd": {
        "description": "使った量を API の値段にした目安（サブスクなので支払いではない）",
        "title": "Cost Usd",
        "type": "number"
       },
       "different_roles": {
        "items": {
         "type": "string"
        },
        "title": "Different Roles",
        "type": "array"
       },
       "evaluators": {
        "additionalProperties": {
         "type": "string"
        },
        "title": "Evaluators",
        "type": "object"
       },
       "first_try_passed": {
        "description": "1 回目の試行で関門を通った章",
        "title": "First Try Passed",
        "type": "integer"
       },
       "input_tokens": {
        "title": "Input Tokens",
        "type": "integer"
       },
       "measurements": {
        "$ref": "#/components/schemas/Measurements"
       },
       "model_lineup": {
        "title": "Model Lineup",
        "type": "string"
       },
       "models": {
        "additionalProperties": {
         "type": "string"
        },
        "title": "Models",
        "type": "object"
       },
       "output_tokens": {
        "title": "Output Tokens",
        "type": "integer"
       },
       "overrides": {
        "additionalProperties": {
         "$ref": "#/components/schemas/Resolved"
        },
        "title": "Overrides",
        "type": "object"
       },
       "passed": {
        "title": "Passed",
        "type": "integer"
       },
       "scored_version": {
        "description": "採点した本のバージョン（採点がなければ空）",
        "title": "Scored Version",
        "type": "string"
       },
       "scores": {
        "items": {
         "$ref": "#/components/schemas/CriterionScore"
        },
        "title": "Scores",
        "type": "array"
       },
       "set_aside": {
        "description": "上限まで不合格で脇に置いた章",
        "title": "Set Aside",
        "type": "integer"
       },
       "simulate": {
        "title": "Simulate",
        "type": "boolean"
       },
       "wait_seconds": {
        "description": "利用枠などを待った時間の合計",
        "title": "Wait Seconds",
        "type": "number"
       },
       "writing_model": {
        "description": "書く役（計画・執筆・仕上げ）のモデル",
        "title": "Writing Model",
        "type": "string"
       }
      },
      "required": [
       "book_id",
       "model_lineup",
       "writing_model",
       "chapters",
       "passed",
       "set_aside",
       "first_try_passed",
       "attempts",
       "input_tokens",
       "output_tokens",
       "cache_read_tokens",
       "cache_creation_tokens",
       "cost_usd",
       "agent_seconds",
       "wait_seconds",
       "agent_errors",
       "scored_version",
       "scores",
       "configuration",
       "simulate",
       "models",
       "overrides",
       "evaluators",
       "measurements",
       "different_roles"
      ],
      "title": "BookComparison",
      "type": "object"
     },
     "BookCreate": {
      "additionalProperties": false,
      "allOf": [
       {
        "if": {
         "not": {
          "properties": {
           "simulate": {
            "const": true
           }
          },
          "required": [
           "simulate"
          ]
         }
        },
        "then": {
         "properties": {
          "slug": {
           "pattern": "^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
          }
         },
         "required": [
          "slug"
         ]
        }
       },
       {
        "if": {
         "not": {
          "properties": {
           "experiment": {
            "const": true
           }
          },
          "required": [
           "experiment"
          ]
         }
        },
        "then": {
         "properties": {
          "model_lineup": {
           "const": "production"
          }
         }
        }
       }
      ],
      "description": "新しい本。\n\nslug（英語の名前）は、本の ID・公開用の名前・控えのリポジトリ book-<slug> の名前になる。\n作り物の本（simulate）だけは slug を空にしてよい（ID は book-<8 桁>）。",
      "properties": {
       "experiment": {
        "default": false,
        "description": "実験の本にする（モデルを比べるための本。#521）",
        "title": "Experiment",
        "type": "boolean"
       },
       "model_lineup": {
        "default": "production",
        "description": "モデルの組み合わせ。production 以外は実験の本だけ。作ったあとは替えない",
        "enum": [
         "production",
         "writers-opus",
         "writers-sonnet",
         "writers-haiku",
         "writers-fable"
        ],
        "title": "Model Lineup",
        "type": "string"
       },
       "name": {
        "description": "本の名前",
        "maxLength": 200,
        "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
        "title": "Name",
        "type": "string"
       },
       "simulate": {
        "default": false,
        "description": "作り物のセッションで動かす",
        "title": "Simulate",
        "type": "boolean"
       },
       "slug": {
        "default": "",
        "description": "英語の名前",
        "pattern": "^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)?$",
        "title": "Slug",
        "type": "string"
       },
       "sources": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Policy"
         },
         {
          "type": "null"
         }
        ],
        "description": "未設定なら従来の Web、空の routes は取得なし"
       }
      },
      "required": [
       "name"
      ],
      "title": "BookCreate",
      "type": "object"
     },
     "BookIdChange": {
      "additionalProperties": false,
      "description": "ID を移したあとの本。former_ids は前の ID（古い URL でも開ける）。",
      "properties": {
       "former_ids": {
        "items": {
         "type": "string"
        },
        "title": "Former Ids",
        "type": "array"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "publish_slug": {
        "title": "Publish Slug",
        "type": "string"
       }
      },
      "required": [
       "id",
       "former_ids",
       "publish_slug"
      ],
      "title": "BookIdChange",
      "type": "object"
     },
     "BookIdChangeRequest": {
      "additionalProperties": false,
      "description": "本の ID を移す先（英語の名前。英小文字・数字・ハイフン）。",
      "properties": {
       "new_id": {
        "pattern": "^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
        "title": "New Id",
        "type": "string"
       }
      },
      "required": [
       "new_id"
      ],
      "title": "BookIdChangeRequest",
      "type": "object"
     },
     "BookInfo": {
      "additionalProperties": false,
      "properties": {
       "created_at": {
        "title": "Created At",
        "type": "string"
       },
       "experiment": {
        "description": "実験の本か（モデルを比べるための本。#521）",
        "title": "Experiment",
        "type": "boolean"
       },
       "id": {
        "description": "本の ID（books/ の下のフォルダ名）",
        "title": "Id",
        "type": "string"
       },
       "model_lineup": {
        "description": "モデルの組み合わせ（本番の本はいつも production）",
        "title": "Model Lineup",
        "type": "string"
       },
       "name": {
        "description": "画面に出す名前",
        "title": "Name",
        "type": "string"
       },
       "problem_set": {
        "description": "実験の本の題材の問題のセット（<id>@<バージョン>。なければ空）",
        "title": "Problem Set",
        "type": "string"
       },
       "publish_slug": {
        "description": "公開用の名前（空なら未設定）",
        "title": "Publish Slug",
        "type": "string"
       },
       "resolved_models": {
        "anyOf": [
         {
          "additionalProperties": {
           "type": "string"
          },
          "type": "object"
         },
         {
          "type": "null"
         }
        ],
        "title": "Resolved Models"
       },
       "role_models": {
        "anyOf": [
         {
          "additionalProperties": {
           "$ref": "#/components/schemas/Resolved"
          },
          "type": "object"
         },
         {
          "type": "null"
         }
        ],
        "title": "Role Models"
       },
       "root": {
        "description": "本のフォルダ",
        "title": "Root",
        "type": "string"
       },
       "simulate": {
        "description": "作り物のセッションで動かす本か",
        "title": "Simulate",
        "type": "boolean"
       }
      },
      "required": [
       "role_models",
       "resolved_models",
       "id",
       "name",
       "root",
       "simulate",
       "created_at",
       "publish_slug",
       "experiment",
       "model_lineup",
       "problem_set"
      ],
      "title": "BookInfo",
      "type": "object"
     },
     "BookPage": {
      "additionalProperties": false,
      "description": "本の一覧の 1 ページ。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/BookSummary"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次に cursor に渡す値",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "BookPage",
      "type": "object"
     },
     "BookRequirements": {
      "additionalProperties": false,
      "description": "本ごとの、確定した要件書のいちばん新しいバージョン。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_name": {
        "title": "Book Name",
        "type": "string"
       },
       "committed_at": {
        "title": "Committed At",
        "type": "string"
       },
       "number": {
        "title": "Number",
        "type": "integer"
       }
      },
      "required": [
       "book_id",
       "book_name",
       "number",
       "committed_at"
      ],
      "title": "BookRequirements",
      "type": "object"
     },
     "BookRequirementsPage": {
      "additionalProperties": false,
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/BookRequirements"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "BookRequirementsPage",
      "type": "object"
     },
     "BookSettings": {
      "additionalProperties": false,
      "description": "本ごとの切り替え（book.json）。",
      "properties": {
       "auto_revise": {
        "description": "採用した修正項目を、見回りが自動で直すか",
        "title": "Auto Revise",
        "type": "boolean"
       },
       "etag": {
        "description": "今の設定の印。PATCH の If-Match に付ける",
        "title": "Etag",
        "type": "string"
       },
       "publish_slug": {
        "description": "公開用の名前（公開したサイトの URL のフォルダ名）",
        "title": "Publish Slug",
        "type": "string"
       },
       "sources": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Policy"
         },
         {
          "type": "null"
         }
        ],
        "description": "未設定なら従来の Web、空の routes は取得なし"
       },
       "verify_code": {
        "description": "章のコードを検証役が動かして確かめるか",
        "title": "Verify Code",
        "type": "boolean"
       },
       "verify_domains": {
        "description": "検証役が取りに行ってよいデータの置き場",
        "items": {
         "type": "string"
        },
        "title": "Verify Domains",
        "type": "array"
       }
      },
      "required": [
       "sources",
       "verify_code",
       "verify_domains",
       "auto_revise",
       "publish_slug",
       "etag"
      ],
      "title": "BookSettings",
      "type": "object"
     },
     "BookSettingsUpdate": {
      "additionalProperties": false,
      "description": "変える設定だけを送る。",
      "properties": {
       "auto_revise": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "title": "Auto Revise"
       },
       "publish_slug": {
        "anyOf": [
         {
          "pattern": "^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Publish Slug"
       },
       "sources": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Policy"
         },
         {
          "type": "null"
         }
        ],
        "description": "未設定なら従来の Web、空の routes は取得なし"
       },
       "verify_code": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "title": "Verify Code"
       },
       "verify_domains": {
        "anyOf": [
         {
          "items": {
           "maxLength": 253,
           "pattern": "^\\s*(\\*\\.)?[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)+\\s*$",
           "type": "string"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "description": "ドメインだけ（https:// やパスは付けない）",
        "title": "Verify Domains"
       }
      },
      "title": "BookSettingsUpdate",
      "type": "object"
     },
     "BookStatusRow": {
      "additionalProperties": false,
      "description": "本 1 冊の状態の行。",
      "properties": {
       "alive": {
        "description": "ループのプロセスが動いているか",
        "title": "Alive",
        "type": "boolean"
       },
       "backup": {
        "$ref": "#/components/schemas/BackupFacts"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "desired": {
        "anyOf": [
         {
          "enum": [
           "running",
           "stopped",
           "idle"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Desired"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "本の状態を読めなかった理由",
        "title": "Error"
       },
       "latest_run": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/LatestRun"
         },
         {
          "type": "null"
         }
        ]
       },
       "phase": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "見ているフェーズ（読めなければ null）",
        "title": "Phase"
       },
       "phase_label": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Phase Label"
       },
       "place": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Place"
         },
         {
          "type": "null"
         }
        ],
        "description": "動いていて、ノードの中にいるときだけ"
       },
       "publish": {
        "description": "テスト公開・公開の順",
        "items": {
         "$ref": "#/components/schemas/PublishFacts"
        },
        "title": "Publish",
        "type": "array"
       },
       "publish_slug": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "公開用の名前（決めていなければ null）",
        "title": "Publish Slug"
       },
       "set_aside": {
        "description": "脇に置いた章（要確認）の数",
        "title": "Set Aside",
        "type": "integer"
       },
       "title": {
        "title": "Title",
        "type": "string"
       },
       "waits": {
        "items": {
         "$ref": "#/components/schemas/Wait"
        },
        "title": "Waits",
        "type": "array"
       },
       "your_turn": {
        "items": {
         "$ref": "#/components/schemas/YourTurnItem"
        },
        "title": "Your Turn",
        "type": "array"
       }
      },
      "required": [
       "book_id",
       "title",
       "phase",
       "phase_label",
       "desired",
       "alive",
       "latest_run",
       "place",
       "waits",
       "set_aside",
       "your_turn",
       "error",
       "publish_slug",
       "backup",
       "publish"
      ],
      "title": "BookStatusRow",
      "type": "object"
     },
     "BookSummary": {
      "additionalProperties": false,
      "description": "本 1 冊のまとめ（本の一覧と本の画面に出す）。",
      "properties": {
       "assets": {
        "items": {
         "$ref": "#/components/schemas/AssetTask"
        },
        "title": "Assets",
        "type": "array"
       },
       "book": {
        "$ref": "#/components/schemas/BookInfo"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "etag": {
        "description": "本（book.json）の今の印。PATCH の If-Match に付ける",
        "title": "Etag",
        "type": "string"
       },
       "finish": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/FinishState"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ仕上げていなければ null"
       },
       "intake": {
        "$ref": "#/components/schemas/IntakeSpecInfo"
       },
       "revisions": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RevisionSummary"
         },
         {
          "type": "null"
         }
        ]
       },
       "settings": {
        "$ref": "#/components/schemas/BookSettings"
       },
       "status": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/LoopStatus"
         },
         {
          "type": "null"
         }
        ],
        "description": "読めなかったときは error に理由"
       },
       "writing": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/WritingProgress"
         },
         {
          "type": "null"
         }
        ]
       },
       "your_turn": {
        "description": "あなたの番（ループを止めているものから順に）",
        "items": {
         "$ref": "#/components/schemas/YourTurnItem"
        },
        "title": "Your Turn",
        "type": "array"
       }
      },
      "required": [
       "book",
       "intake",
       "writing",
       "assets",
       "revisions",
       "finish",
       "settings",
       "status",
       "your_turn",
       "error",
       "etag"
      ],
      "title": "BookSummary",
      "type": "object"
     },
     "BookTrashed": {
      "additionalProperties": false,
      "properties": {
       "id": {
        "title": "Id",
        "type": "string"
       },
       "moved_to": {
        "description": "移した先（books/ からの相対パス）",
        "title": "Moved To",
        "type": "string"
       }
      },
      "required": [
       "id",
       "moved_to"
      ],
      "title": "BookTrashed",
      "type": "object"
     },
     "BookUpdate": {
      "additionalProperties": false,
      "properties": {
       "name": {
        "description": "画面に出す名前",
        "maxLength": 200,
        "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
        "title": "Name",
        "type": "string"
       }
      },
      "required": [
       "name"
      ],
      "title": "BookUpdate",
      "type": "object"
     },
     "Candidate": {
      "additionalProperties": false,
      "properties": {
       "efforts": {
        "default": [],
        "items": {
         "type": "string"
        },
        "title": "Efforts",
        "type": "array"
       },
       "family": {
        "title": "Family",
        "type": "string"
       },
       "latest": {
        "default": false,
        "title": "Latest",
        "type": "boolean"
       },
       "model_id": {
        "title": "Model Id",
        "type": "string"
       },
       "provider": {
        "enum": [
         "claude",
         "codex"
        ],
        "title": "Provider",
        "type": "string"
       },
       "roles": {
        "default": [],
        "items": {
         "type": "string"
        },
        "title": "Roles",
        "type": "array"
       },
       "version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Version"
       }
      },
      "required": [
       "provider",
       "family",
       "model_id",
       "version",
       "latest",
       "efforts",
       "roles"
      ],
      "title": "Candidate",
      "type": "object"
     },
     "ChangeApplied": {
      "additionalProperties": false,
      "description": "一部を直した結果。",
      "properties": {
       "added_chapters": {
        "description": "足した章の ID",
        "items": {
         "type": "string"
        },
        "title": "Added Chapters",
        "type": "array"
       },
       "design_version": {
        "title": "Design Version",
        "type": "integer"
       },
       "items": {
        "description": "足した修正項目の ID",
        "items": {
         "type": "string"
        },
        "title": "Items",
        "type": "array"
       },
       "renumber": {
        "description": "番号をそろえる修正項目にしたページ",
        "items": {
         "type": "string"
        },
        "title": "Renumber",
        "type": "array"
       },
       "rewrite": {
        "description": "書き直す修正項目にした章の ID",
        "items": {
         "type": "string"
        },
        "title": "Rewrite",
        "type": "array"
       }
      },
      "required": [
       "design_version",
       "added_chapters",
       "rewrite",
       "renumber",
       "items"
      ],
      "title": "ChangeApplied",
      "type": "object"
     },
     "ChangeDecided": {
      "additionalProperties": false,
      "properties": {
       "change": {
        "$ref": "#/components/schemas/RequirementsChange"
       },
       "job": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/JobInfo"
         },
         {
          "type": "null"
         }
        ],
        "description": "始めた設計書の書き換え（一部を直すとき）"
       },
       "status": {
        "$ref": "#/components/schemas/LoopStatus"
       }
      },
      "required": [
       "change",
       "status",
       "job"
      ],
      "title": "ChangeDecided",
      "type": "object"
     },
     "ChangeDecisionRequest": {
      "additionalProperties": false,
      "properties": {
       "decision": {
        "description": "partial：設計書の一部を直して続ける、whole：計画からやり直す",
        "enum": [
         "partial",
         "whole"
        ],
        "title": "Decision",
        "type": "string"
       }
      },
      "required": [
       "decision"
      ],
      "title": "ChangeDecisionRequest",
      "type": "object"
     },
     "ChapterChange": {
      "additionalProperties": false,
      "description": "記録 1 件で本文が変わった章 1 つ。",
      "properties": {
       "added": {
        "description": "足したまとまり（段落・見出しなど）の数",
        "minimum": 0.0,
        "title": "Added",
        "type": "integer"
       },
       "chapter_id": {
        "title": "Chapter Id",
        "type": "string"
       },
       "number": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "設計書の並び順の番号（設計書にない章は null）",
        "title": "Number"
       },
       "removed": {
        "description": "消したまとまりの数",
        "minimum": 0.0,
        "title": "Removed",
        "type": "integer"
       },
       "status": {
        "description": "足した（added）・直した（changed）・消した（removed）",
        "enum": [
         "added",
         "changed",
         "removed"
        ],
        "title": "Status",
        "type": "string"
       },
       "title": {
        "description": "章の題（設計書にない章は空）",
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "chapter_id",
       "number",
       "title",
       "status",
       "added",
       "removed"
      ],
      "title": "ChapterChange",
      "type": "object"
     },
     "ChapterCounts": {
      "additionalProperties": false,
      "properties": {
       "needs_human": {
        "title": "Needs Human",
        "type": "integer"
       },
       "passed": {
        "title": "Passed",
        "type": "integer"
       },
       "todo": {
        "title": "Todo",
        "type": "integer"
       }
      },
      "required": [
       "todo",
       "passed",
       "needs_human"
      ],
      "title": "ChapterCounts",
      "type": "object"
     },
     "ChapterCountsAll": {
      "additionalProperties": false,
      "description": "状態ごとの章の数（絞り込みによらず本の全部）。waiting は todo のうち素材待ち。",
      "properties": {
       "needs_human": {
        "title": "Needs Human",
        "type": "integer"
       },
       "passed": {
        "title": "Passed",
        "type": "integer"
       },
       "todo": {
        "title": "Todo",
        "type": "integer"
       },
       "waiting": {
        "title": "Waiting",
        "type": "integer"
       }
      },
      "required": [
       "passed",
       "needs_human",
       "todo",
       "waiting"
      ],
      "title": "ChapterCountsAll",
      "type": "object"
     },
     "ChapterDetail": {
      "additionalProperties": false,
      "description": "章 1 つ：今の様子、周ごとの判定、この章を直す修正項目。",
      "properties": {
       "chapter": {
        "$ref": "#/components/schemas/ChapterItem"
       },
       "revisions": {
        "description": "この章を直す修正項目（古い順）",
        "items": {
         "$ref": "#/components/schemas/Revision"
        },
        "title": "Revisions",
        "type": "array"
       },
       "rounds": {
        "description": "試行と周の順",
        "items": {
         "$ref": "#/components/schemas/ChapterRound"
        },
        "title": "Rounds",
        "type": "array"
       }
      },
      "required": [
       "chapter",
       "rounds",
       "revisions"
      ],
      "title": "ChapterDetail",
      "type": "object"
     },
     "ChapterDiff": {
      "additionalProperties": false,
      "description": "記録 1 件での章 1 つの本文の差分。",
      "properties": {
       "added": {
        "minimum": 0.0,
        "title": "Added",
        "type": "integer"
       },
       "blocks": {
        "items": {
         "$ref": "#/components/schemas/DiffBlock"
        },
        "title": "Blocks",
        "type": "array"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "title": "Book Version",
        "type": "string"
       },
       "chapter_id": {
        "title": "Chapter Id",
        "type": "string"
       },
       "number": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Number"
       },
       "parent": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Parent"
       },
       "removed": {
        "minimum": 0.0,
        "title": "Removed",
        "type": "integer"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "book_id",
       "book_version",
       "parent",
       "chapter_id",
       "number",
       "title",
       "added",
       "removed",
       "blocks"
      ],
      "title": "ChapterDiff",
      "type": "object"
     },
     "ChapterItem": {
      "additionalProperties": false,
      "description": "章 1 つの今の様子（write/progress.json）。",
      "properties": {
       "attempts": {
        "description": "終えた試行の数",
        "minimum": 0.0,
        "title": "Attempts",
        "type": "integer"
       },
       "id": {
        "description": "章の ID（ch01 など）",
        "title": "Id",
        "type": "string"
       },
       "note": {
        "description": "最後の結果",
        "title": "Note",
        "type": "string"
       },
       "note_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後の結果の言い方（決まった文のとき。画面が言い直す。#470）",
        "title": "Note Code"
       },
       "note_values": {
        "additionalProperties": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "description": "差し込む値",
        "title": "Note Values",
        "type": "object"
       },
       "page": {
        "description": "成果物（site/）に章のページがあるか",
        "title": "Page",
        "type": "boolean"
       },
       "part_id": {
        "description": "部の ID",
        "title": "Part Id",
        "type": "string"
       },
       "status": {
        "description": "合格・要確認・これから",
        "enum": [
         "todo",
         "passed",
         "needs_human"
        ],
        "title": "Status",
        "type": "string"
       },
       "status_label": {
        "description": "画面に出す状態の名前（素材待ちを含む）",
        "title": "Status Label",
        "type": "string"
       },
       "title": {
        "description": "章の題",
        "title": "Title",
        "type": "string"
       },
       "waiting_for": {
        "description": "まだ置かれていない素材の ID",
        "items": {
         "type": "string"
        },
        "title": "Waiting For",
        "type": "array"
       }
      },
      "required": [
       "id",
       "title",
       "part_id",
       "status",
       "status_label",
       "attempts",
       "note",
       "note_code",
       "note_values",
       "waiting_for",
       "page"
      ],
      "title": "ChapterItem",
      "type": "object"
     },
     "ChapterNote": {
      "additionalProperties": false,
      "properties": {
       "id": {
        "title": "Id",
        "type": "string"
       },
       "note": {
        "title": "Note",
        "type": "string"
       },
       "note_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後の結果の言い方（決まった文のとき。画面が言い直す。#470）",
        "title": "Note Code"
       },
       "note_values": {
        "additionalProperties": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "description": "差し込む値",
        "title": "Note Values",
        "type": "object"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "id",
       "title",
       "note",
       "note_code",
       "note_values"
      ],
      "title": "ChapterNote",
      "type": "object"
     },
     "ChapterPage": {
      "additionalProperties": false,
      "description": "章の一覧の 1 ページ（設計書の並び順）。",
      "properties": {
       "counts": {
        "$ref": "#/components/schemas/ChapterCountsAll"
       },
       "items": {
        "items": {
         "$ref": "#/components/schemas/ChapterItem"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次に cursor に渡す値",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "counts",
       "next_cursor"
      ],
      "title": "ChapterPage",
      "type": "object"
     },
     "ChapterRewrite": {
      "additionalProperties": false,
      "properties": {
       "chapter_id": {
        "title": "Chapter Id",
        "type": "string"
       },
       "reason": {
        "title": "Reason",
        "type": "string"
       }
      },
      "required": [
       "chapter_id",
       "reason"
      ],
      "title": "ChapterRewrite",
      "type": "object"
     },
     "ChapterRound": {
      "additionalProperties": false,
      "description": "周 1 つの記録（write/rounds/<章>/<試行>-<周>/）。判定がまだなければ null。",
      "properties": {
       "attempt": {
        "description": "試行",
        "minimum": 1.0,
        "title": "Attempt",
        "type": "integer"
       },
       "citations": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RoundReview"
         },
         {
          "type": "null"
         }
        ],
        "description": "出典の検査"
       },
       "content": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RoundReview"
         },
         {
          "type": "null"
         }
        ],
        "description": "内容の検査"
       },
       "round": {
        "description": "周",
        "minimum": 1.0,
        "title": "Round",
        "type": "integer"
       },
       "verify": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RoundReview"
         },
         {
          "type": "null"
         }
        ],
        "description": "コードの検証（入れた本だけ）"
       },
       "writer_summary": {
        "description": "執筆役の要約",
        "title": "Writer Summary",
        "type": "string"
       }
      },
      "required": [
       "attempt",
       "round",
       "writer_summary",
       "content",
       "citations",
       "verify"
      ],
      "title": "ChapterRound",
      "type": "object"
     },
     "ChapterSummary": {
      "additionalProperties": false,
      "properties": {
       "attempts": {
        "description": "終えた試行の数",
        "title": "Attempts",
        "type": "integer"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "note": {
        "description": "最後の結果",
        "title": "Note",
        "type": "string"
       },
       "note_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後の結果の言い方（決まった文のとき。画面が言い直す。#470）",
        "title": "Note Code"
       },
       "note_values": {
        "additionalProperties": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "description": "差し込む値",
        "title": "Note Values",
        "type": "object"
       },
       "page": {
        "description": "ページを書き出したか",
        "title": "Page",
        "type": "boolean"
       },
       "part_id": {
        "title": "Part Id",
        "type": "string"
       },
       "status": {
        "enum": [
         "todo",
         "passed",
         "needs_human"
        ],
        "title": "Status",
        "type": "string"
       },
       "status_label": {
        "title": "Status Label",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       },
       "waiting_for": {
        "description": "まだ置かれていない素材の ID",
        "items": {
         "type": "string"
        },
        "title": "Waiting For",
        "type": "array"
       }
      },
      "required": [
       "id",
       "title",
       "part_id",
       "status",
       "status_label",
       "attempts",
       "note",
       "note_code",
       "note_values",
       "waiting_for",
       "page"
      ],
      "title": "ChapterSummary",
      "type": "object"
     },
     "ChatEntry": {
      "additionalProperties": false,
      "description": "会話の 1 行。agent は答えと聞き返しと案、user は発言と答え、system は案を反映した記録。",
      "properties": {
       "answers": {
        "additionalProperties": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "items": {
            "type": "string"
           },
           "type": "array"
          }
         ]
        },
        "description": "聞き返しの ID → 答え",
        "title": "Answers",
        "type": "object"
       },
       "item": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "system：案から作った・変えた修正項目の ID",
        "title": "Item"
       },
       "page": {
        "anyOf": [
         {
          "enum": [
           "home",
           "books",
           "settings",
           "status",
           "traces",
           "trace",
           "guide",
           "platform",
           "book",
           "intake",
           "docs",
           "chapters",
           "chapter",
           "runs",
           "run",
           "outputs",
           "scores",
           "releases",
           "changes",
           "finish",
           "revise",
           "ledger",
           "links",
           "bookSettings"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "発言したときに開いていた画面のページ",
        "title": "Page"
       },
       "proposal": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "system：反映した案の ID",
        "title": "Proposal"
       },
       "proposals": {
        "items": {
         "$ref": "#/components/schemas/ChatProposal"
        },
        "title": "Proposals",
        "type": "array"
       },
       "questions": {
        "items": {
         "$ref": "#/components/schemas/Question"
        },
        "title": "Questions",
        "type": "array"
       },
       "role": {
        "enum": [
         "agent",
         "user",
         "system"
        ],
        "title": "Role",
        "type": "string"
       },
       "text": {
        "title": "Text",
        "type": "string"
       },
       "time": {
        "title": "Time",
        "type": "string"
       }
      },
      "required": [
       "role",
       "time",
       "text",
       "page",
       "questions",
       "answers",
       "proposals",
       "proposal",
       "item"
      ],
      "title": "ChatEntry",
      "type": "object"
     },
     "ChatMessageCreate": {
      "additionalProperties": false,
      "anyOf": [
       {
        "properties": {
         "text": {
          "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]"
         }
        },
        "required": [
         "text"
        ]
       },
       {
        "properties": {
         "answers": {
          "minProperties": 1
         }
        },
        "required": [
         "answers"
        ]
       }
      ],
      "description": "発言か、聞き返しへの答え（どちらかは要る。約束にも anyOf で書く）。",
      "properties": {
       "answers": {
        "additionalProperties": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "items": {
            "type": "string"
           },
           "type": "array"
          }
         ]
        },
        "description": "聞き返しの ID → 答え",
        "title": "Answers",
        "type": "object"
       },
       "page": {
        "default": "book",
        "description": "今開いている画面のページ",
        "enum": [
         "home",
         "books",
         "settings",
         "status",
         "traces",
         "trace",
         "guide",
         "platform",
         "book",
         "intake",
         "docs",
         "chapters",
         "chapter",
         "runs",
         "run",
         "outputs",
         "scores",
         "releases",
         "changes",
         "finish",
         "revise",
         "ledger",
         "links",
         "bookSettings"
        ],
        "title": "Page",
        "type": "string"
       },
       "text": {
        "default": "",
        "maxLength": 20000,
        "title": "Text",
        "type": "string"
       }
      },
      "title": "ChatMessageCreate",
      "type": "object"
     },
     "ChatProposal": {
      "additionalProperties": false,
      "description": "修正項目の案（「修正」のページでだけ出す）。押すと :accept で修正項目になる。",
      "properties": {
       "id": {
        "title": "Id",
        "type": "string"
       },
       "item_id": {
        "description": "retry・decline のとき：対象の修正項目（ほかは空）",
        "title": "Item Id",
        "type": "string"
       },
       "kind": {
        "description": "fix・rewrite：新しい修正項目（直す・章を書き直す）。retry・decline：今ある修正項目をやり直す・見送る",
        "enum": [
         "fix",
         "rewrite",
         "retry",
         "decline"
        ],
        "title": "Kind",
        "type": "string"
       },
       "location": {
        "title": "Location",
        "type": "string"
       },
       "pages": {
        "items": {
         "type": "string"
        },
        "title": "Pages",
        "type": "array"
       },
       "problem": {
        "title": "Problem",
        "type": "string"
       },
       "request": {
        "title": "Request",
        "type": "string"
       }
      },
      "required": [
       "id",
       "kind",
       "item_id",
       "pages",
       "location",
       "problem",
       "request"
      ],
      "title": "ChatProposal",
      "type": "object"
     },
     "ChatState": {
      "additionalProperties": false,
      "properties": {
       "accepted": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "修正項目にした案の ID → 修正項目の ID",
        "title": "Accepted",
        "type": "object"
       },
       "activity": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Activity"
         },
         {
          "type": "null"
         }
        ],
        "description": "考えている途中なら、何をしているか"
       },
       "busy": {
        "description": "エージェントが考えている途中か",
        "title": "Busy",
        "type": "boolean"
       },
       "conversation": {
        "items": {
         "$ref": "#/components/schemas/ChatEntry"
        },
        "title": "Conversation",
        "type": "array"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後のターンが失敗した理由",
        "title": "Error"
       },
       "pending_questions": {
        "description": "まだ答えていない聞き返し",
        "items": {
         "$ref": "#/components/schemas/Question"
        },
        "title": "Pending Questions",
        "type": "array"
       }
      },
      "required": [
       "conversation",
       "accepted",
       "pending_questions",
       "busy",
       "error",
       "activity"
      ],
      "title": "ChatState",
      "type": "object"
     },
     "Checkpoint": {
      "additionalProperties": false,
      "properties": {
       "current": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/CurrentNode"
         },
         {
          "type": "null"
         }
        ],
        "description": "ノードの切れ目では null"
       },
       "edge_counts": {
        "additionalProperties": {
         "type": "integer"
        },
        "title": "Edge Counts",
        "type": "object"
       },
       "frames": {
        "items": {
         "$ref": "#/components/schemas/Frame"
        },
        "title": "Frames",
        "type": "array"
       },
       "step": {
        "title": "Step",
        "type": "integer"
       }
      },
      "required": [
       "frames",
       "step",
       "edge_counts",
       "current"
      ],
      "title": "Checkpoint",
      "type": "object"
     },
     "Choice-Input": {
      "additionalProperties": false,
      "properties": {
       "effort": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Effort"
       },
       "family": {
        "title": "Family",
        "type": "string"
       },
       "policy": {
        "default": "latest",
        "enum": [
         "latest",
         "fixed"
        ],
        "title": "Policy",
        "type": "string"
       },
       "provider": {
        "enum": [
         "claude",
         "codex"
        ],
        "title": "Provider",
        "type": "string"
       },
       "version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Version"
       }
      },
      "required": [
       "provider",
       "family"
      ],
      "title": "Choice",
      "type": "object"
     },
     "Choice-Output": {
      "additionalProperties": false,
      "properties": {
       "effort": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Effort"
       },
       "family": {
        "title": "Family",
        "type": "string"
       },
       "policy": {
        "default": "latest",
        "enum": [
         "latest",
         "fixed"
        ],
        "title": "Policy",
        "type": "string"
       },
       "provider": {
        "enum": [
         "claude",
         "codex"
        ],
        "title": "Provider",
        "type": "string"
       },
       "version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Version"
       }
      },
      "required": [
       "provider",
       "family",
       "policy",
       "version",
       "effort"
      ],
      "title": "Choice",
      "type": "object"
     },
     "CommittedRequirements": {
      "additionalProperties": false,
      "description": "確定した結果。設計書がなければ計画が始まり、あれば影響の見積もりが始まる。",
      "properties": {
       "job": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/JobInfo"
         },
         {
          "type": "null"
         }
        ],
        "description": "始めた影響の見積もり（設計書がある本のとき）"
       },
       "status": {
        "$ref": "#/components/schemas/LoopStatus"
       },
       "version": {
        "$ref": "#/components/schemas/RequirementsVersionInfo"
       }
      },
      "required": [
       "version",
       "status",
       "job"
      ],
      "title": "CommittedRequirements",
      "type": "object"
     },
     "CoverSummary": {
      "additionalProperties": false,
      "description": "表紙の本文（章の数には入れない）。",
      "properties": {
       "attempts": {
        "title": "Attempts",
        "type": "integer"
       },
       "note": {
        "title": "Note",
        "type": "string"
       },
       "note_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後の結果の言い方（決まった文のとき。画面が言い直す。#470）",
        "title": "Note Code"
       },
       "note_values": {
        "additionalProperties": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "description": "差し込む値",
        "title": "Note Values",
        "type": "object"
       },
       "status": {
        "enum": [
         "todo",
         "passed",
         "needs_human"
        ],
        "title": "Status",
        "type": "string"
       },
       "status_label": {
        "title": "Status Label",
        "type": "string"
       },
       "written": {
        "title": "Written",
        "type": "boolean"
       }
      },
      "required": [
       "status",
       "status_label",
       "attempts",
       "note",
       "note_code",
       "note_values",
       "written"
      ],
      "title": "CoverSummary",
      "type": "object"
     },
     "CreatedBook": {
      "additionalProperties": false,
      "properties": {
       "assets": {
        "items": {
         "$ref": "#/components/schemas/AssetTask"
        },
        "title": "Assets",
        "type": "array"
       },
       "backup_error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "控えのリポジトリを作れなかった理由",
        "title": "Backup Error"
       },
       "book": {
        "$ref": "#/components/schemas/BookInfo"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "etag": {
        "description": "本（book.json）の今の印。PATCH の If-Match に付ける",
        "title": "Etag",
        "type": "string"
       },
       "finish": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/FinishState"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ仕上げていなければ null"
       },
       "intake": {
        "$ref": "#/components/schemas/IntakeSpecInfo"
       },
       "revisions": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RevisionSummary"
         },
         {
          "type": "null"
         }
        ]
       },
       "settings": {
        "$ref": "#/components/schemas/BookSettings"
       },
       "status": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/LoopStatus"
         },
         {
          "type": "null"
         }
        ],
        "description": "読めなかったときは error に理由"
       },
       "writing": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/WritingProgress"
         },
         {
          "type": "null"
         }
        ]
       },
       "your_turn": {
        "description": "あなたの番（ループを止めているものから順に）",
        "items": {
         "$ref": "#/components/schemas/YourTurnItem"
        },
        "title": "Your Turn",
        "type": "array"
       }
      },
      "required": [
       "book",
       "intake",
       "writing",
       "assets",
       "revisions",
       "finish",
       "settings",
       "status",
       "your_turn",
       "error",
       "etag",
       "backup_error"
      ],
      "title": "CreatedBook",
      "type": "object"
     },
     "CriterionScore": {
      "additionalProperties": false,
      "properties": {
       "average": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "点の平均（0〜1）。点が付いた章がなければ空",
        "title": "Average"
       },
       "graded": {
        "description": "点が付いた章の数",
        "title": "Graded",
        "type": "integer"
       },
       "name": {
        "description": "物差しの項目",
        "title": "Name",
        "type": "string"
       },
       "rubric": {
        "description": "物差しの名前",
        "title": "Rubric",
        "type": "string"
       }
      },
      "required": [
       "rubric",
       "name",
       "average",
       "graded"
      ],
      "title": "CriterionScore",
      "type": "object"
     },
     "CriterionSummary": {
      "additionalProperties": false,
      "description": "物差しの項目 1 つの、本全体のまとめ。",
      "properties": {
       "average": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "点の平均（0〜1）。点が付いた章がなければ空",
        "title": "Average"
       },
       "description": {
        "description": "基準の文面",
        "title": "Description",
        "type": "string"
       },
       "graded": {
        "description": "点が付いた章の数",
        "title": "Graded",
        "type": "integer"
       },
       "name": {
        "description": "物差しの項目",
        "title": "Name",
        "type": "string"
       },
       "passed": {
        "description": "合格した章の数",
        "title": "Passed",
        "type": "integer"
       }
      },
      "required": [
       "name",
       "description",
       "passed",
       "graded",
       "average"
      ],
      "title": "CriterionSummary",
      "type": "object"
     },
     "CurrentNode": {
      "additionalProperties": false,
      "description": "実行中のノード。",
      "properties": {
       "graph": {
        "title": "Graph",
        "type": "string"
       },
       "node": {
        "title": "Node",
        "type": "string"
       },
       "span_id": {
        "title": "Span Id",
        "type": "string"
       },
       "started_at": {
        "title": "Started At",
        "type": "string"
       }
      },
      "required": [
       "graph",
       "node",
       "span_id",
       "started_at"
      ],
      "title": "CurrentNode",
      "type": "object"
     },
     "DailyUsage": {
      "additionalProperties": false,
      "description": "1 日・1 冊ぶんのエージェントの呼び出しの数・費用・トークン。",
      "properties": {
       "agent_calls": {
        "description": "エージェントを呼んだ回数",
        "minimum": 0.0,
        "title": "Agent Calls",
        "type": "integer"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "cache_creation_tokens": {
        "minimum": 0.0,
        "title": "Cache Creation Tokens",
        "type": "integer"
       },
       "cache_read_tokens": {
        "minimum": 0.0,
        "title": "Cache Read Tokens",
        "type": "integer"
       },
       "cost_usd": {
        "description": "費用（USD。サブスクでも API の値段で数えた目安）",
        "minimum": 0.0,
        "title": "Cost Usd",
        "type": "number"
       },
       "date": {
        "description": "日（YYYY-MM-DD。utc_offset_minutes の時差で区切る）",
        "title": "Date",
        "type": "string"
       },
       "input_tokens": {
        "minimum": 0.0,
        "title": "Input Tokens",
        "type": "integer"
       },
       "output_tokens": {
        "minimum": 0.0,
        "title": "Output Tokens",
        "type": "integer"
       }
      },
      "required": [
       "date",
       "book_id",
       "agent_calls",
       "cost_usd",
       "input_tokens",
       "output_tokens",
       "cache_read_tokens",
       "cache_creation_tokens"
      ],
      "title": "DailyUsage",
      "type": "object"
     },
     "DailyUsageList": {
      "additionalProperties": false,
      "description": "期間の中の、日ごと・本ごとの費用（日・本の順。記録のない日と本は入らない）。",
      "properties": {
       "days": {
        "items": {
         "$ref": "#/components/schemas/DailyUsage"
        },
        "title": "Days",
        "type": "array"
       }
      },
      "required": [
       "days"
      ],
      "title": "DailyUsageList",
      "type": "object"
     },
     "Deployment": {
      "additionalProperties": false,
      "description": "出した 1 回（配布の記録。書き換えない）。",
      "properties": {
       "action": {
        "$ref": "#/components/schemas/DeploymentAction"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "リリースのもとにした本のバージョン",
        "title": "Book Version",
        "type": "string"
       },
       "changed": {
        "description": "false なら、前と同じ中身で公開用リポジトリは変わっていない",
        "title": "Changed",
        "type": "boolean"
       },
       "environment": {
        "$ref": "#/components/schemas/PublishTarget",
        "description": "公開の先"
       },
       "error": {
        "description": "失敗したときの理由（成功なら空）",
        "title": "Error",
        "type": "string"
       },
       "finished_at": {
        "description": "終わった時刻（ISO 8601）",
        "title": "Finished At",
        "type": "string"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "release_id": {
        "description": "出したリリース",
        "title": "Release Id",
        "type": "string"
       },
       "site_commit": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "公開用リポジトリのブランチの先頭の commit",
        "title": "Site Commit"
       },
       "slug": {
        "description": "公開用の名前",
        "title": "Slug",
        "type": "string"
       },
       "started_at": {
        "description": "始めた時刻（ISO 8601）",
        "title": "Started At",
        "type": "string"
       },
       "status": {
        "$ref": "#/components/schemas/DeploymentStatus"
       }
      },
      "required": [
       "id",
       "environment",
       "slug",
       "book_id",
       "release_id",
       "book_version",
       "action",
       "started_at",
       "finished_at",
       "status",
       "changed",
       "site_commit",
       "error"
      ],
      "title": "Deployment",
      "type": "object"
     },
     "DeploymentAction": {
      "enum": [
       "deploy",
       "promote",
       "rollback"
      ],
      "title": "DeploymentAction",
      "type": "string"
     },
     "DeploymentStatus": {
      "enum": [
       "succeeded",
       "failed"
      ],
      "title": "DeploymentStatus",
      "type": "string"
     },
     "Deployments": {
      "additionalProperties": false,
      "description": "本の配布の記録（#319）。",
      "properties": {
       "environments": {
        "items": {
         "$ref": "#/components/schemas/EnvironmentState"
        },
        "title": "Environments",
        "type": "array"
       },
       "history": {
        "description": "新しい順の記録（20 件まで）",
        "items": {
         "$ref": "#/components/schemas/Deployment"
        },
        "title": "History",
        "type": "array"
       }
      },
      "required": [
       "environments",
       "history"
      ],
      "title": "Deployments",
      "type": "object"
     },
     "DiffBlock": {
      "additionalProperties": false,
      "description": "差分のまとまり 1 つ。",
      "properties": {
       "count": {
        "description": "まとまりの数（省いたときは省いた数、ほかは 1）",
        "minimum": 1.0,
        "title": "Count",
        "type": "integer"
       },
       "kind": {
        "description": "変わっていない（same）・足した（added）・消した（removed）・省いた（skipped）",
        "enum": [
         "same",
         "added",
         "removed",
         "skipped"
        ],
        "title": "Kind",
        "type": "string"
       },
       "text": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "まとまりの字（省いたときは null）",
        "title": "Text"
       }
      },
      "required": [
       "kind",
       "text",
       "count"
      ],
      "title": "DiffBlock",
      "type": "object"
     },
     "DomainTable": {
      "additionalProperties": false,
      "description": "本づくりのフェーズが出す、今の様子の表（章の一覧・修正項目など）。",
      "properties": {
       "columns": {
        "items": {
         "type": "string"
        },
        "title": "Columns",
        "type": "array"
       },
       "rows": {
        "items": {
         "items": {
          "anyOf": [
           {
            "type": "string"
           },
           {
            "type": "integer"
           },
           {
            "type": "number"
           },
           {
            "type": "boolean"
           },
           {
            "type": "null"
           }
          ]
         },
         "type": "array"
        },
        "title": "Rows",
        "type": "array"
       },
       "title": {
        "default": "",
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "title",
       "columns",
       "rows"
      ],
      "title": "DomainTable",
      "type": "object"
     },
     "EnvironmentState": {
      "additionalProperties": false,
      "description": "公開の先 1 つの今の中身と、戻せるリリース。",
      "properties": {
       "current": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Deployment"
         },
         {
          "type": "null"
         }
        ],
        "description": "今出ているもの（最後に成功した 1 回）"
       },
       "rollback_candidates": {
        "description": "前に出していて、置き場に残っているリリース（新しい順）",
        "items": {
         "$ref": "#/components/schemas/Deployment"
        },
        "title": "Rollback Candidates",
        "type": "array"
       },
       "target": {
        "$ref": "#/components/schemas/PublishTarget"
       }
      },
      "required": [
       "target",
       "current",
       "rollback_candidates"
      ],
      "title": "EnvironmentState",
      "type": "object"
     },
     "EvaluateRequest": {
      "additionalProperties": false,
      "properties": {
       "target": {
        "$ref": "#/components/schemas/PublishTarget",
        "default": "production",
        "description": "採点する公開の先。production は公開、preview はテスト公開に今出ている本"
       }
      },
      "title": "EvaluateRequest",
      "type": "object"
     },
     "EvaluationRun": {
      "additionalProperties": false,
      "description": "残してある採点の 1 回（物差しごとに、いちばん新しいもの）。",
      "properties": {
       "book_version": {
        "description": "採点した本のバージョン",
        "title": "Book Version",
        "type": "string"
       },
       "evaluator_version": {
        "description": "採点役と物差しの指紋。違えば点を比べない",
        "title": "Evaluator Version",
        "type": "string"
       },
       "finished_at": {
        "title": "Finished At",
        "type": "string"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "release_id": {
        "title": "Release Id",
        "type": "string"
       },
       "rubric": {
        "description": "使った物差しの名前",
        "title": "Rubric",
        "type": "string"
       },
       "scores": {
        "items": {
         "$ref": "#/components/schemas/EvaluationScore"
        },
        "title": "Scores",
        "type": "array"
       },
       "started_at": {
        "title": "Started At",
        "type": "string"
       },
       "target": {
        "enum": [
         "production",
         "preview",
         "experiment"
        ],
        "title": "Target",
        "type": "string"
       }
      },
      "required": [
       "id",
       "target",
       "release_id",
       "book_version",
       "rubric",
       "evaluator_version",
       "started_at",
       "finished_at",
       "scores"
      ],
      "title": "EvaluationRun",
      "type": "object"
     },
     "EvaluationScore": {
      "additionalProperties": false,
      "description": "章 1 つ・物差しの項目 1 つの点（約束 3 の評価の記録）。",
      "properties": {
       "chapter_id": {
        "title": "Chapter Id",
        "type": "string"
       },
       "explanation": {
        "description": "測った数や理由",
        "title": "Explanation",
        "type": "string"
       },
       "name": {
        "description": "物差しの項目",
        "title": "Name",
        "type": "string"
       },
       "score_label": {
        "$ref": "#/components/schemas/ScoreLabel",
        "description": "pass・fail・needs_human（点を付けられなかった）"
       },
       "score_value": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "基準にどれだけ届いたか（0〜1）",
        "title": "Score Value"
       }
      },
      "required": [
       "chapter_id",
       "name",
       "score_label",
       "score_value",
       "explanation"
      ],
      "title": "EvaluationScore",
      "type": "object"
     },
     "Evaluations": {
      "additionalProperties": false,
      "description": "本の採点の記録と、LLM の採点の仕事の様子。",
      "properties": {
       "llm_available": {
        "description": "LLM の採点役を動かせるか（アプリのログインを使う）",
        "title": "Llm Available",
        "type": "boolean"
       },
       "llm_error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "最後の LLM の採点が失敗していれば、その理由",
        "title": "Llm Error"
       },
       "llm_running": {
        "description": "LLM の採点が動いている途中か",
        "title": "Llm Running",
        "type": "boolean"
       },
       "runs": {
        "description": "物差しごとに、いちばん新しい採点",
        "items": {
         "$ref": "#/components/schemas/EvaluationRun"
        },
        "title": "Runs",
        "type": "array"
       }
      },
      "required": [
       "runs",
       "llm_available",
       "llm_running",
       "llm_error"
      ],
      "title": "Evaluations",
      "type": "object"
     },
     "EventData": {
      "additionalProperties": false,
      "description": "イベントの小さな中身。種類によって使う項目が違い、使わない項目は null。",
      "properties": {
       "changed": {
        "anyOf": [
         {
          "items": {
           "type": "string"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "description": "server.updated：変わったもの（code_outdated・login）",
        "title": "Changed"
       },
       "created": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "description": "book.updated：本が増えた",
        "title": "Created"
       },
       "deleted": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "description": "book.updated：本が消えた",
        "title": "Deleted"
       },
       "job_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "job.updated の仕事",
        "title": "Job Id"
       },
       "run_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "run.updated・run.spans_appended の実行",
        "title": "Run Id"
       }
      },
      "required": [
       "run_id",
       "job_id",
       "created",
       "deleted",
       "changed"
      ],
      "title": "EventData",
      "type": "object"
     },
     "EventMessage": {
      "additionalProperties": false,
      "description": "変化のイベント。何が変わったかだけを運ぶ。受けた側は、その資源を GET で読み直す。",
      "properties": {
       "book_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "どの本か（サーバー全体のことなら null）",
        "title": "Book Id"
       },
       "data": {
        "$ref": "#/components/schemas/EventData"
       },
       "id": {
        "description": "通し番号（大きいほど新しい。起こし直しても前より大きい）",
        "title": "Id",
        "type": "integer"
       },
       "time": {
        "title": "Time",
        "type": "string"
       },
       "type": {
        "enum": [
         "book.updated",
         "loop.changed",
         "run.updated",
         "run.spans_appended",
         "job.updated",
         "intake.updated",
         "chat.updated",
         "revisions.updated",
         "ledger.updated",
         "versions.updated",
         "notification.created",
         "server.updated"
        ],
        "title": "Type",
        "type": "string"
       }
      },
      "required": [
       "id",
       "type",
       "book_id",
       "data",
       "time"
      ],
      "title": "EventMessage",
      "type": "object"
     },
     "EventPage": {
      "additionalProperties": false,
      "description": "after より後のイベント（古い順）。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/EventMessage"
        },
        "title": "Items",
        "type": "array"
       },
       "last_event_id": {
        "description": "いちばん新しいイベントの番号。次はこれを after に渡す",
        "title": "Last Event Id",
        "type": "integer"
       },
       "resync": {
        "description": "after が覚えている範囲より前（か知らない番号）。全部を GET で読み直してから、last_event_id の続きを受け取る",
        "title": "Resync",
        "type": "boolean"
       }
      },
      "required": [
       "items",
       "last_event_id",
       "resync"
      ],
      "title": "EventPage",
      "type": "object"
     },
     "ExperimentBookEvaluation": {
      "additionalProperties": false,
      "description": "実験の本 1 冊を、最新の記録のバージョンで採点した結果。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "採点した本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "evaluator_version": {
        "description": "採点役と物差しの指紋。違えば点を比べない",
        "title": "Evaluator Version",
        "type": "string"
       },
       "release_id": {
        "description": "採点したリリース（約束 5）。実験の本は空",
        "title": "Release Id",
        "type": "string"
       },
       "rubric": {
        "description": "使った物差しの名前",
        "title": "Rubric",
        "type": "string"
       },
       "scores": {
        "items": {
         "$ref": "#/components/schemas/EvaluationScore"
        },
        "title": "Scores",
        "type": "array"
       },
       "target": {
        "enum": [
         "production",
         "preview",
         "experiment"
        ],
        "title": "Target",
        "type": "string"
       }
      },
      "required": [
       "target",
       "release_id",
       "book_version",
       "rubric",
       "evaluator_version",
       "scores",
       "book_id"
      ],
      "title": "ExperimentBookEvaluation",
      "type": "object"
     },
     "ExperimentComparison": {
      "additionalProperties": false,
      "properties": {
       "books": {
        "items": {
         "$ref": "#/components/schemas/BookComparison"
        },
        "title": "Books",
        "type": "array"
       },
       "lineups": {
        "items": {
         "$ref": "#/components/schemas/LineupComparison"
        },
        "title": "Lineups",
        "type": "array"
       },
       "problem_set": {
        "title": "Problem Set",
        "type": "string"
       }
      },
      "required": [
       "problem_set",
       "books",
       "lineups"
      ],
      "title": "ExperimentComparison",
      "type": "object"
     },
     "ExperimentEvaluation": {
      "additionalProperties": false,
      "description": "問題のセットの実験の本を、機械の採点役で 1 冊ずつ採点した結果。",
      "properties": {
       "books": {
        "items": {
         "$ref": "#/components/schemas/ExperimentBookEvaluation"
        },
        "title": "Books",
        "type": "array"
       },
       "problem_set": {
        "title": "Problem Set",
        "type": "string"
       },
       "skipped": {
        "description": "採点しなかった本（まだ記録がない など）",
        "items": {
         "$ref": "#/components/schemas/SkippedBook"
        },
        "title": "Skipped",
        "type": "array"
       }
      },
      "required": [
       "problem_set",
       "books",
       "skipped"
      ],
      "title": "ExperimentEvaluation",
      "type": "object"
     },
     "ExperimentLlmJobs": {
      "additionalProperties": false,
      "description": "問題のセットの実験の本ごとに始めた、LLM の採点の仕事。",
      "properties": {
       "jobs": {
        "items": {
         "$ref": "#/components/schemas/JobInfo"
        },
        "title": "Jobs",
        "type": "array"
       },
       "problem_set": {
        "title": "Problem Set",
        "type": "string"
       },
       "skipped": {
        "description": "仕事を始めなかった本（まだ記録がない など）",
        "items": {
         "$ref": "#/components/schemas/SkippedBook"
        },
        "title": "Skipped",
        "type": "array"
       }
      },
      "required": [
       "problem_set",
       "jobs",
       "skipped"
      ],
      "title": "ExperimentLlmJobs",
      "type": "object"
     },
     "ExperimentRequest": {
      "additionalProperties": false,
      "description": "問題のセットから、モデルの組み合わせごとに実験の本を作る。",
      "properties": {
       "copies": {
        "default": 2,
        "description": "組み合わせごとに作る冊数。LLM の答えは揺れるので 2 以上をすすめる",
        "maximum": 3.0,
        "minimum": 1.0,
        "title": "Copies",
        "type": "integer"
       },
       "lineups": {
        "description": "比べるモデルの組み合わせ（重ねない）",
        "items": {
         "enum": [
          "production",
          "writers-opus",
          "writers-sonnet",
          "writers-haiku",
          "writers-fable"
         ],
         "type": "string"
        },
        "maxItems": 5,
        "minItems": 1,
        "title": "Lineups",
        "type": "array"
       },
       "overrides": {
        "additionalProperties": {
         "$ref": "#/components/schemas/Choice-Input"
        },
        "maxProperties": 14,
        "title": "Overrides",
        "type": "object"
       },
       "problem_set": {
        "description": "問題のセット（<id>@<バージョン>）",
        "pattern": "^[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?@[1-9][0-9]{0,3}$",
        "title": "Problem Set",
        "type": "string"
       },
       "simulate": {
        "default": false,
        "description": "作り物のセッションで動かす",
        "title": "Simulate",
        "type": "boolean"
       },
       "start": {
        "default": true,
        "description": "作ったらすぐ計画のループを始める",
        "title": "Start",
        "type": "boolean"
       }
      },
      "required": [
       "problem_set",
       "lineups"
      ],
      "title": "ExperimentRequest",
      "type": "object"
     },
     "ExperimentStarted": {
      "additionalProperties": false,
      "properties": {
       "books": {
        "items": {
         "$ref": "#/components/schemas/BookInfo"
        },
        "title": "Books",
        "type": "array"
       },
       "problem_set": {
        "$ref": "#/components/schemas/ProblemSetInfo"
       }
      },
      "required": [
       "problem_set",
       "books"
      ],
      "title": "ExperimentStarted",
      "type": "object"
     },
     "FinishChecks": {
      "additionalProperties": false,
      "description": "直したあとに全ページに通した機械の検査。",
      "properties": {
       "problems": {
        "items": {
         "type": "string"
        },
        "title": "Problems",
        "type": "array"
       },
       "summary": {
        "default": "",
        "title": "Summary",
        "type": "string"
       }
      },
      "required": [
       "summary",
       "problems"
      ],
      "title": "FinishChecks",
      "type": "object"
     },
     "FinishFinding": {
      "additionalProperties": false,
      "description": "レビューの指摘 1 件。",
      "properties": {
       "fix": {
        "description": "直し方の案",
        "title": "Fix",
        "type": "string"
       },
       "kind": {
        "description": "表記・用語・言い回し・図は直す。食い違いは人が判断する",
        "enum": [
         "表記",
         "用語",
         "言い回し",
         "図",
         "食い違い"
        ],
        "title": "Kind",
        "type": "string"
       },
       "location": {
        "title": "Location",
        "type": "string"
       },
       "number": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "直す指摘の通し番号（仕上げエージェントの結果の finding と対応）",
        "title": "Number"
       },
       "pages": {
        "description": "関わるページの ID",
        "items": {
         "type": "string"
        },
        "title": "Pages",
        "type": "array"
       },
       "problem": {
        "title": "Problem",
        "type": "string"
       },
       "review": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "指摘したレビューの名前",
        "title": "Review"
       }
      },
      "required": [
       "kind",
       "pages",
       "location",
       "problem",
       "fix",
       "review",
       "number"
      ],
      "title": "FinishFinding",
      "type": "object"
     },
     "FinishReport": {
      "additionalProperties": false,
      "properties": {
       "assumptions": {
        "description": "設計書の前提",
        "items": {
         "type": "string"
        },
        "title": "Assumptions",
        "type": "array"
       },
       "automatic": {
        "description": "仕上げエージェントが直す指摘",
        "items": {
         "$ref": "#/components/schemas/FinishFinding"
        },
        "title": "Automatic",
        "type": "array"
       },
       "check_items": {
        "description": "機械の検査から作った修正項目の ID",
        "items": {
         "type": "string"
        },
        "title": "Check Items",
        "type": "array"
       },
       "checks": {
        "$ref": "#/components/schemas/FinishChecks"
       },
       "created_at": {
        "title": "Created At",
        "type": "string"
       },
       "diff": {
        "description": "差分のファイル（本のフォルダからの相対パス）",
        "title": "Diff",
        "type": "string"
       },
       "finisher": {
        "$ref": "#/components/schemas/FinisherReport"
       },
       "human": {
        "description": "人が判断する指摘",
        "items": {
         "$ref": "#/components/schemas/FinishFinding"
        },
        "title": "Human",
        "type": "array"
       },
       "human_items": {
        "description": "人が判断する指摘から作った修正項目の ID",
        "items": {
         "type": "string"
        },
        "title": "Human Items",
        "type": "array"
       },
       "ledger": {
        "$ref": "#/components/schemas/LedgerTally"
       },
       "ledger_candidates": {
        "default": 0,
        "description": "台帳の候補の数",
        "title": "Ledger Candidates",
        "type": "integer"
       },
       "ledger_conflicts": {
        "description": "決めごとの食い違いの記録（Markdown）",
        "title": "Ledger Conflicts",
        "type": "string"
       },
       "limitations": {
        "description": "レビューが見られなかったこと",
        "items": {
         "type": "string"
        },
        "title": "Limitations",
        "type": "array"
       },
       "needs_human_chapters": {
        "description": "要確認のまま残った章",
        "items": {
         "$ref": "#/components/schemas/ChapterNote"
        },
        "title": "Needs Human Chapters",
        "type": "array"
       },
       "reviews": {
        "items": {
         "$ref": "#/components/schemas/FinishReview"
        },
        "title": "Reviews",
        "type": "array"
       }
      },
      "required": [
       "created_at",
       "reviews",
       "automatic",
       "finisher",
       "human",
       "human_items",
       "check_items",
       "ledger_candidates",
       "ledger",
       "checks",
       "diff",
       "needs_human_chapters",
       "assumptions",
       "ledger_conflicts",
       "limitations"
      ],
      "title": "FinishReport",
      "type": "object"
     },
     "FinishReview": {
      "additionalProperties": false,
      "description": "レビュー 1 つの所見。",
      "properties": {
       "findings": {
        "items": {
         "$ref": "#/components/schemas/FinishFinding"
        },
        "title": "Findings",
        "type": "array"
       },
       "ledger_candidates": {
        "items": {
         "$ref": "#/components/schemas/LedgerProposal"
        },
        "title": "Ledger Candidates",
        "type": "array"
       },
       "limitations": {
        "default": "",
        "description": "見られなかったこと",
        "title": "Limitations",
        "type": "string"
       },
       "name": {
        "description": "記録の名前（部の ID とレビューの種類）",
        "title": "Name",
        "type": "string"
       },
       "part_summary": {
        "description": "部ごとのレビューが読み取った、その部で言っていること",
        "items": {
         "type": "string"
        },
        "title": "Part Summary",
        "type": "array"
       },
       "summary": {
        "title": "Summary",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "name",
       "title",
       "summary",
       "findings",
       "limitations",
       "part_summary",
       "ledger_candidates"
      ],
      "title": "FinishReview",
      "type": "object"
     },
     "FinishState": {
      "additionalProperties": false,
      "description": "仕上げの状態。completed：仕上げのグラフが終わった（ここから修正のフェーズ）。\npending：計画をやり直したので、章がそろったらもう一度仕上げる（report は前の仕上げのもの）。\nawaiting_human は前の作り（人が完成にしていたころ）の名残で、仕上げ済みとして扱う。",
      "properties": {
       "completed_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Completed At"
       },
       "note": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Note"
       },
       "status": {
        "anyOf": [
         {
          "enum": [
           "completed",
           "pending",
           "awaiting_human"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ仕上げていなければ null",
        "title": "Status"
       }
      },
      "required": [
       "status",
       "completed_at",
       "note"
      ],
      "title": "FinishState",
      "type": "object"
     },
     "FinishView": {
      "additionalProperties": false,
      "description": "仕上げの状態と報告、仕上げエージェントが直した差分。",
      "properties": {
       "diff": {
        "description": "仕上げエージェントが直した差分（unified diff）",
        "title": "Diff",
        "type": "string"
       },
       "report": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/FinishReport"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ報告がなければ null"
       },
       "state": {
        "$ref": "#/components/schemas/FinishState"
       }
      },
      "required": [
       "state",
       "report",
       "diff"
      ],
      "title": "FinishView",
      "type": "object"
     },
     "FinisherBatch": {
      "additionalProperties": false,
      "properties": {
       "findings": {
        "description": "束にした指摘の番号",
        "items": {
         "type": "integer"
        },
        "title": "Findings",
        "type": "array"
       },
       "summary": {
        "title": "Summary",
        "type": "string"
       }
      },
      "required": [
       "summary",
       "findings"
      ],
      "title": "FinisherBatch",
      "type": "object"
     },
     "FinisherReport": {
      "additionalProperties": false,
      "description": "仕上げエージェントが直した結果。",
      "properties": {
       "batches": {
        "items": {
         "$ref": "#/components/schemas/FinisherBatch"
        },
        "title": "Batches",
        "type": "array"
       },
       "results": {
        "items": {
         "$ref": "#/components/schemas/FixResult"
        },
        "title": "Results",
        "type": "array"
       },
       "summary": {
        "default": "",
        "title": "Summary",
        "type": "string"
       }
      },
      "required": [
       "summary",
       "batches",
       "results"
      ],
      "title": "FinisherReport",
      "type": "object"
     },
     "FixResult": {
      "additionalProperties": false,
      "properties": {
       "done": {
        "title": "Done",
        "type": "boolean"
       },
       "finding": {
        "description": "指摘の番号",
        "title": "Finding",
        "type": "integer"
       },
       "note": {
        "description": "何をどう直したか。直さなかったなら理由",
        "title": "Note",
        "type": "string"
       }
      },
      "required": [
       "finding",
       "done",
       "note"
      ],
      "title": "FixResult",
      "type": "object"
     },
     "Frame": {
      "additionalProperties": false,
      "description": "グラフの入れ子 1 段。",
      "properties": {
       "context": {
        "additionalProperties": {
         "$ref": "#/components/schemas/JsonValue"
        },
        "description": "文脈（グラフごとに項目が違う。エンジンは中身を知らない）",
        "title": "Context",
        "type": "object"
       },
       "graph": {
        "title": "Graph",
        "type": "string"
       },
       "node": {
        "title": "Node",
        "type": "string"
       },
       "trace_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "仕事の単位のグラフの段だけ：その段のトレースの ID",
        "title": "Trace Id"
       }
      },
      "required": [
       "graph",
       "node",
       "context",
       "trace_id"
      ],
      "title": "Frame",
      "type": "object"
     },
     "GraphCatalog": {
      "additionalProperties": false,
      "description": "実行で使える全グラフと全役。",
      "properties": {
       "entry": {
        "description": "入口のグラフの名前",
        "title": "Entry",
        "type": "string"
       },
       "graphs": {
        "additionalProperties": {
         "$ref": "#/components/schemas/GraphDefinition"
        },
        "title": "Graphs",
        "type": "object"
       },
       "roles": {
        "additionalProperties": {
         "$ref": "#/components/schemas/RoleDescription"
        },
        "title": "Roles",
        "type": "object"
       }
      },
      "required": [
       "entry",
       "graphs",
       "roles"
      ],
      "title": "GraphCatalog",
      "type": "object"
     },
     "GraphDefinition": {
      "additionalProperties": false,
      "properties": {
       "edges": {
        "items": {
         "$ref": "#/components/schemas/GraphEdge"
        },
        "title": "Edges",
        "type": "array"
       },
       "entry": {
        "title": "Entry",
        "type": "string"
       },
       "label": {
        "title": "Label",
        "type": "string"
       },
       "name": {
        "title": "Name",
        "type": "string"
       },
       "nodes": {
        "items": {
         "$ref": "#/components/schemas/GraphNode"
        },
        "title": "Nodes",
        "type": "array"
       },
       "own_trace": {
        "default": false,
        "description": "子グラフとして入るたびに、新しいトレースを始めるか（#348）",
        "title": "Own Trace",
        "type": "boolean"
       },
       "version": {
        "title": "Version",
        "type": "string"
       }
      },
      "required": [
       "name",
       "version",
       "entry",
       "label",
       "nodes",
       "edges",
       "own_trace"
      ],
      "title": "GraphDefinition",
      "type": "object"
     },
     "GraphEdge": {
      "additionalProperties": false,
      "properties": {
       "label": {
        "title": "Label",
        "type": "string"
       },
       "on": {
        "description": "結果の札（* はどの札でも）",
        "title": "On",
        "type": "string"
       },
       "source": {
        "title": "Source",
        "type": "string"
       },
       "target": {
        "title": "Target",
        "type": "string"
       },
       "when": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "条件の名前（なければ常に通る）",
        "title": "When"
       }
      },
      "required": [
       "source",
       "on",
       "target",
       "when",
       "label"
      ],
      "title": "GraphEdge",
      "type": "object"
     },
     "GraphNode": {
      "additionalProperties": false,
      "properties": {
       "exports": {
        "description": "子グラフから親へ書き戻すキー",
        "items": {
         "type": "string"
        },
        "title": "Exports",
        "type": "array"
       },
       "function": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "function：関数の名前",
        "title": "Function"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "kind": {
        "enum": [
         "agent",
         "function",
         "subgraph",
         "end"
        ],
        "title": "Kind",
        "type": "string"
       },
       "label": {
        "title": "Label",
        "type": "string"
       },
       "outcomes": {
        "description": "返しうる結果の札",
        "items": {
         "type": "string"
        },
        "title": "Outcomes",
        "type": "array"
       },
       "role": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "agent：役の名前",
        "title": "Role"
       },
       "subgraph": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "subgraph：子グラフの名前",
        "title": "Subgraph"
       }
      },
      "required": [
       "id",
       "kind",
       "outcomes",
       "label",
       "role",
       "function",
       "subgraph",
       "exports"
      ],
      "title": "GraphNode",
      "type": "object"
     },
     "Health": {
      "additionalProperties": false,
      "description": "生きているか（鍵なしで読める）。",
      "properties": {
       "ok": {
        "title": "Ok",
        "type": "boolean"
       }
      },
      "required": [
       "ok"
      ],
      "title": "Health",
      "type": "object"
     },
     "IntakeEntry": {
      "additionalProperties": false,
      "description": "要件定義の会話の 1 件。",
      "properties": {
       "answers": {
        "anyOf": [
         {
          "additionalProperties": {
           "anyOf": [
            {
             "type": "string"
            },
            {
             "items": {
              "type": "string"
             },
             "type": "array"
            }
           ]
          },
          "type": "object"
         },
         {
          "type": "null"
         }
        ],
        "description": "質問の ID ごとの人の答え",
        "title": "Answers"
       },
       "draft_patch": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RequirementsDocument"
         },
         {
          "type": "null"
         }
        ],
        "description": "このターンでエージェントが下書きに足した・直した項目"
       },
       "edited": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "description": "人が下書きを直接直した知らせ",
        "title": "Edited"
       },
       "questions": {
        "anyOf": [
         {
          "items": {
           "$ref": "#/components/schemas/Question"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "description": "エージェントが聞いたこと",
        "title": "Questions"
       },
       "ready": {
        "anyOf": [
         {
          "type": "boolean"
         },
         {
          "type": "null"
         }
        ],
        "description": "エージェントから見て確定できる状態か",
        "title": "Ready"
       },
       "role": {
        "enum": [
         "agent",
         "user",
         "system"
        ],
        "title": "Role",
        "type": "string"
       },
       "text": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Text"
       },
       "time": {
        "title": "Time",
        "type": "string"
       },
       "version": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "確定したバージョンの番号（確定の知らせ）",
        "title": "Version"
       }
      },
      "required": [
       "role",
       "time",
       "text",
       "questions",
       "answers",
       "draft_patch",
       "ready",
       "version",
       "edited"
      ],
      "title": "IntakeEntry",
      "type": "object"
     },
     "IntakeFieldText": {
      "additionalProperties": false,
      "description": "要件書の項目 1 つの、ある言語での名前と説明。",
      "properties": {
       "description": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Description"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "title",
       "description"
      ],
      "title": "IntakeFieldText",
      "type": "object"
     },
     "IntakeResource": {
      "additionalProperties": false,
      "description": "人が置いた資料と、エージェントが読めるか（#71）。",
      "properties": {
       "empty_pages": {
        "description": "文字を取り出せなかったページの数（PDF）",
        "title": "Empty Pages",
        "type": "integer"
       },
       "kind": {
        "enum": [
         "pdf",
         "text",
         "image",
         "other"
        ],
        "title": "Kind",
        "type": "string"
       },
       "kind_label": {
        "title": "Kind Label",
        "type": "string"
       },
       "name": {
        "title": "Name",
        "type": "string"
       },
       "note": {
        "title": "Note",
        "type": "string"
       },
       "pages": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Pages"
       },
       "read_path": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "エージェントが読む、読める形にしたファイル",
        "title": "Read Path"
       },
       "readable": {
        "title": "Readable",
        "type": "boolean"
       },
       "size": {
        "description": "バイト数",
        "title": "Size",
        "type": "integer"
       },
       "summary": {
        "description": "画面に出す一言",
        "title": "Summary",
        "type": "string"
       }
      },
      "required": [
       "name",
       "size",
       "kind",
       "kind_label",
       "readable",
       "read_path",
       "pages",
       "empty_pages",
       "note",
       "summary"
      ],
      "title": "IntakeResource",
      "type": "object"
     },
     "IntakeSpecInfo": {
      "additionalProperties": false,
      "description": "要件書の項目の形（要件定義の画面がフォームを作るのに使う）。",
      "properties": {
       "first_message": {
        "description": "要件定義の最初の質問（会話の初めに入る）",
        "title": "First Message",
        "type": "string"
       },
       "schema": {
        "$ref": "#/components/schemas/JsonSchemaDocument"
       },
       "title": {
        "title": "Title",
        "type": "string"
       },
       "translations": {
        "additionalProperties": {
         "$ref": "#/components/schemas/IntakeSpecTranslation"
        },
        "description": "言語（en など）→ 言い方。日本語は title と schema のまま",
        "title": "Translations",
        "type": "object"
       }
      },
      "required": [
       "title",
       "schema",
       "first_message",
       "translations"
      ],
      "title": "IntakeSpecInfo",
      "type": "object"
     },
     "IntakeSpecTranslation": {
      "additionalProperties": false,
      "description": "要件書の形の、日本語でない言語での言い方（分野の設定が持つ。#460）。",
      "properties": {
       "fields": {
        "additionalProperties": {
         "$ref": "#/components/schemas/IntakeFieldText"
        },
        "description": "項目の名前 → 名前と説明",
        "title": "Fields",
        "type": "object"
       },
       "first_message": {
        "title": "First Message",
        "type": "string"
       },
       "options": {
        "additionalProperties": {
         "additionalProperties": {
          "type": "string"
         },
         "type": "object"
        },
        "description": "項目の名前 → 選択肢の値 → 言い方",
        "title": "Options",
        "type": "object"
       },
       "problems": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "検査の結果の code → 文（{{field}}・{{items}} などに値を差し込む）",
        "title": "Problems",
        "type": "object"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "title",
       "first_message",
       "fields",
       "options",
       "problems"
      ],
      "title": "IntakeSpecTranslation",
      "type": "object"
     },
     "IntakeState": {
      "additionalProperties": false,
      "description": "要件定義の今の状態。",
      "properties": {
       "activity": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Activity"
         },
         {
          "type": "null"
         }
        ]
       },
       "busy": {
        "description": "エージェントが考えている途中か",
        "title": "Busy",
        "type": "boolean"
       },
       "can_commit": {
        "title": "Can Commit",
        "type": "boolean"
       },
       "change": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RequirementsChange"
         },
         {
          "type": "null"
         }
        ]
       },
       "committed": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RequirementsDocument"
         },
         {
          "type": "null"
         }
        ],
        "description": "いちばん新しいバージョンの中身"
       },
       "conversation": {
        "items": {
         "$ref": "#/components/schemas/IntakeEntry"
        },
        "title": "Conversation",
        "type": "array"
       },
       "draft": {
        "$ref": "#/components/schemas/RequirementsDocument"
       },
       "draft_etag": {
        "description": "下書きの印。直す・確定するときに If-Match に入れる",
        "title": "Draft Etag",
        "type": "string"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "直前のターンで起きた誤り",
        "title": "Error"
       },
       "pending_questions": {
        "description": "まだ答えていない質問",
        "items": {
         "$ref": "#/components/schemas/Question"
        },
        "title": "Pending Questions",
        "type": "array"
       },
       "problem_details": {
        "description": "problems と同じ順の、code と値（#460）",
        "items": {
         "$ref": "#/components/schemas/RequirementsProblem"
        },
        "title": "Problem Details",
        "type": "array"
       },
       "problems": {
        "description": "確定を止めている検査の結果",
        "items": {
         "type": "string"
        },
        "title": "Problems",
        "type": "array"
       },
       "resources": {
        "items": {
         "$ref": "#/components/schemas/IntakeResource"
        },
        "title": "Resources",
        "type": "array"
       },
       "versions": {
        "description": "確定したバージョン（古い順）",
        "items": {
         "$ref": "#/components/schemas/RequirementsVersionInfo"
        },
        "title": "Versions",
        "type": "array"
       }
      },
      "required": [
       "conversation",
       "draft",
       "draft_etag",
       "problems",
       "problem_details",
       "can_commit",
       "versions",
       "pending_questions",
       "busy",
       "error",
       "activity",
       "committed",
       "change",
       "resources"
      ],
      "title": "IntakeState",
      "type": "object"
     },
     "IntakeTurn": {
      "additionalProperties": false,
      "description": "人の番：質問への答えと、自由に書いた文。",
      "properties": {
       "answers": {
        "additionalProperties": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "items": {
            "type": "string"
           },
           "type": "array"
          }
         ]
        },
        "title": "Answers",
        "type": "object"
       },
       "text": {
        "default": "",
        "title": "Text",
        "type": "string"
       }
      },
      "title": "IntakeTurn",
      "type": "object"
     },
     "InvalidField": {
      "description": "送った中身のうち、約束と合わなかったところ（422 の errors）。",
      "properties": {
       "loc": {
        "description": "合わなかった場所（body・query と、その中の項目名）",
        "items": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "type": "integer"
          }
         ]
        },
        "title": "Loc",
        "type": "array"
       },
       "msg": {
        "title": "Msg",
        "type": "string"
       },
       "type": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Type"
       }
      },
      "required": [
       "loc",
       "msg"
      ],
      "title": "InvalidField",
      "type": "object"
     },
     "JobInfo": {
      "additionalProperties": false,
      "description": "受け付けた仕事。終わるまでは state が queued か running。",
      "properties": {
       "accepted_at": {
        "title": "Accepted At",
        "type": "string"
       },
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "失敗・取り消しの理由",
        "title": "Error"
       },
       "finished_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Finished At"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "kind": {
        "enum": [
         "intake_turn",
         "requirements_assessment",
         "requirements_update",
         "chat_turn",
         "llm_evaluation",
         "publish",
         "rollback",
         "backup_repository",
         "backup_push",
         "ledger_triage",
         "check_import"
        ],
        "title": "Kind",
        "type": "string"
       },
       "result_url": {
        "description": "終わったら読みに行く資源",
        "title": "Result Url",
        "type": "string"
       },
       "started_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Started At"
       },
       "state": {
        "enum": [
         "queued",
         "running",
         "succeeded",
         "failed",
         "canceled"
        ],
        "title": "State",
        "type": "string"
       },
       "summary": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "何をしたかの一言（公開した URL・振り分けた数など。終わるまでは null）",
        "title": "Summary"
       }
      },
      "required": [
       "id",
       "kind",
       "book_id",
       "state",
       "accepted_at",
       "started_at",
       "finished_at",
       "error",
       "summary",
       "result_url"
      ],
      "title": "JobInfo",
      "type": "object"
     },
     "JobPage": {
      "additionalProperties": false,
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/JobInfo"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "JobPage",
      "type": "object"
     },
     "JsonSchemaDocument": {
      "additionalProperties": {
       "$ref": "#/components/schemas/JsonValue"
      },
      "description": "JSON Schema の文書そのもの（要件書の項目の形など）。\n\n中身は JSON Schema の決まりに従う、自由な形。",
      "title": "JsonSchemaDocument",
      "type": "object"
     },
     "JsonValue": {},
     "LatestRun": {
      "additionalProperties": false,
      "properties": {
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "graph": {
        "title": "Graph",
        "type": "string"
       },
       "graph_label": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Graph Label"
       },
       "outcome": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Outcome"
       },
       "outcome_label": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Outcome Label"
       },
       "run_id": {
        "title": "Run Id",
        "type": "string"
       },
       "started_at": {
        "title": "Started At",
        "type": "string"
       },
       "status": {
        "enum": [
         "running",
         "waiting",
         "completed",
         "stopped",
         "paused",
         "failed"
        ],
        "title": "Status",
        "type": "string"
       },
       "updated_at": {
        "title": "Updated At",
        "type": "string"
       },
       "wait_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待ちの理由の code（#466）",
        "title": "Wait Code"
       },
       "wait_reason": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Wait Reason"
       },
       "wait_until": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Wait Until"
       },
       "wait_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "待ちの理由の値",
        "title": "Wait Values",
        "type": "object"
       }
      },
      "required": [
       "run_id",
       "graph",
       "status",
       "started_at",
       "updated_at",
       "wait_until",
       "wait_reason",
       "wait_code",
       "wait_values",
       "outcome",
       "graph_label",
       "outcome_label",
       "error"
      ],
      "title": "LatestRun",
      "type": "object"
     },
     "LedgerApproval": {
      "additionalProperties": false,
      "properties": {
       "replace": {
        "default": false,
        "description": "矛盾する決定を取り消して（却下にして）承認する",
        "title": "Replace",
        "type": "boolean"
       }
      },
      "title": "LedgerApproval",
      "type": "object"
     },
     "LedgerBulkApproval": {
      "additionalProperties": false,
      "properties": {
       "approved": {
        "description": "承認した候補の数",
        "title": "Approved",
        "type": "integer"
       },
       "held": {
        "description": "決定と矛盾して、承認せずに残した候補の数",
        "title": "Held",
        "type": "integer"
       },
       "revisions_added": {
        "description": "本文を直すために足した修正項目（採用）の数",
        "title": "Revisions Added",
        "type": "integer"
       }
      },
      "required": [
       "approved",
       "held",
       "revisions_added"
      ],
      "title": "LedgerBulkApproval",
      "type": "object"
     },
     "LedgerConflict": {
      "additionalProperties": false,
      "description": "候補と矛盾する決定。",
      "properties": {
       "id": {
        "title": "Id",
        "type": "string"
       },
       "reason": {
        "title": "Reason",
        "type": "string"
       },
       "subject": {
        "title": "Subject",
        "type": "string"
       },
       "value": {
        "title": "Value",
        "type": "string"
       }
      },
      "required": [
       "id",
       "subject",
       "value",
       "reason"
      ],
      "title": "LedgerConflict",
      "type": "object"
     },
     "LedgerCounts": {
      "additionalProperties": false,
      "description": "状態ごとの数（一覧の区切りによらず、台帳の全部を数える）。",
      "properties": {
       "candidate": {
        "title": "Candidate",
        "type": "integer"
       },
       "decided": {
        "title": "Decided",
        "type": "integer"
       },
       "rejected": {
        "title": "Rejected",
        "type": "integer"
       }
      },
      "required": [
       "decided",
       "candidate",
       "rejected"
      ],
      "title": "LedgerCounts",
      "type": "object"
     },
     "LedgerEntry": {
      "additionalProperties": false,
      "description": "決めごと。直すときは etag を If-Match に入れる。",
      "properties": {
       "avoid": {
        "description": "使ってはいけない言い方",
        "items": {
         "type": "string"
        },
        "title": "Avoid",
        "type": "array"
       },
       "basis": {
        "description": "根拠。資料のキーか URL、または決めた理由",
        "title": "Basis",
        "type": "string"
       },
       "conflicts": {
        "description": "候補と矛盾する決定（候補でなければ空）",
        "items": {
         "$ref": "#/components/schemas/LedgerConflict"
        },
        "title": "Conflicts",
        "type": "array"
       },
       "decided_in": {
        "description": "決めた章の ID。計画で決めたものは「計画」",
        "title": "Decided In",
        "type": "string"
       },
       "etag": {
        "description": "今の印（直すときに If-Match に入れる）",
        "title": "Etag",
        "type": "string"
       },
       "id": {
        "description": "台帳の中の番号（L001 など）",
        "title": "Id",
        "type": "string"
       },
       "kind": {
        "enum": [
         "用語",
         "定義",
         "数値",
         "バージョン",
         "名前",
         "命名の規則",
         "表記"
        ],
        "title": "Kind",
        "type": "string"
       },
       "note": {
        "description": "自動の振り分けのメモ（却下や置き換えの理由）",
        "title": "Note",
        "type": "string"
       },
       "status": {
        "description": "decided：決定（機械の検査と役が守る）。candidate：候補。rejected：却下",
        "enum": [
         "decided",
         "candidate",
         "rejected"
        ],
        "title": "Status",
        "type": "string"
       },
       "subject": {
        "description": "何についての決めごとか",
        "title": "Subject",
        "type": "string"
       },
       "value": {
        "description": "この本での正しい書き方・値",
        "title": "Value",
        "type": "string"
       }
      },
      "required": [
       "id",
       "kind",
       "subject",
       "value",
       "avoid",
       "basis",
       "decided_in",
       "status",
       "note",
       "conflicts",
       "etag"
      ],
      "title": "LedgerEntry",
      "type": "object"
     },
     "LedgerEntryChange": {
      "additionalProperties": false,
      "description": "決めごとを変えた結果。",
      "properties": {
       "entry": {
        "$ref": "#/components/schemas/LedgerEntry"
       },
       "revisions_added": {
        "description": "本文をそろえるために足した修正項目（採用）の数",
        "title": "Revisions Added",
        "type": "integer"
       }
      },
      "required": [
       "entry",
       "revisions_added"
      ],
      "title": "LedgerEntryChange",
      "type": "object"
     },
     "LedgerEntryPage": {
      "additionalProperties": false,
      "description": "決めごとの一覧の 1 ページ（番号の順）。",
      "properties": {
       "counts": {
        "$ref": "#/components/schemas/LedgerCounts"
       },
       "items": {
        "items": {
         "$ref": "#/components/schemas/LedgerEntry"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次のページの cursor",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor",
       "counts"
      ],
      "title": "LedgerEntryPage",
      "type": "object"
     },
     "LedgerEntryUpdate": {
      "additionalProperties": false,
      "description": "候補を承認する前に直す（送った項目だけ）。決定は値の置き換え（:replace-value）で変える。",
      "properties": {
       "avoid": {
        "anyOf": [
         {
          "items": {
           "maxLength": 1000,
           "type": "string"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "title": "Avoid"
       },
       "subject": {
        "anyOf": [
         {
          "maxLength": 1000,
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Subject"
       },
       "value": {
        "anyOf": [
         {
          "maxLength": 1000,
          "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Value"
       }
      },
      "title": "LedgerEntryUpdate",
      "type": "object"
     },
     "LedgerProposal": {
      "additionalProperties": false,
      "description": "レビューが見つけた、台帳に載せるべき決めごと。",
      "properties": {
       "avoid": {
        "items": {
         "type": "string"
        },
        "title": "Avoid",
        "type": "array"
       },
       "basis": {
        "title": "Basis",
        "type": "string"
       },
       "kind": {
        "enum": [
         "用語",
         "定義",
         "数値",
         "バージョン",
         "名前",
         "命名の規則",
         "表記"
        ],
        "title": "Kind",
        "type": "string"
       },
       "subject": {
        "title": "Subject",
        "type": "string"
       },
       "value": {
        "title": "Value",
        "type": "string"
       }
      },
      "required": [
       "kind",
       "subject",
       "value",
       "avoid",
       "basis"
      ],
      "title": "LedgerProposal",
      "type": "object"
     },
     "LedgerTally": {
      "additionalProperties": false,
      "properties": {
       "added": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "台帳に直接足していたころの数",
        "title": "Added"
       },
       "candidates": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "台帳の候補に足した数",
        "title": "Candidates"
       },
       "conflicts": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "台帳と食い違った数",
        "title": "Conflicts"
       }
      },
      "required": [
       "candidates",
       "conflicts",
       "added"
      ],
      "title": "LedgerTally",
      "type": "object"
     },
     "LedgerValueReplacement": {
      "additionalProperties": false,
      "description": "決定の値を差し替える。前の値は使ってはいけない言い方になり、本文をそろえる修正項目が足される。",
      "properties": {
       "avoid": {
        "anyOf": [
         {
          "items": {
           "maxLength": 1000,
           "type": "string"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "description": "使ってはいけない言い方（送らなければ今のまま）",
        "title": "Avoid"
       },
       "value": {
        "description": "新しい値",
        "maxLength": 1000,
        "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
        "title": "Value",
        "type": "string"
       }
      },
      "required": [
       "value"
      ],
      "title": "LedgerValueReplacement",
      "type": "object"
     },
     "LineupComparison": {
      "additionalProperties": false,
      "description": "組み合わせ 1 つのまとめ。割合は、組み合わせの本の章を全部足してから割る。",
      "properties": {
       "agent_seconds_mean": {
        "title": "Agent Seconds Mean",
        "type": "number"
       },
       "attempts_per_passed": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "通った章 1 つあたりの試行の数",
        "title": "Attempts Per Passed"
       },
       "books": {
        "title": "Books",
        "type": "integer"
       },
       "configuration": {
        "title": "Configuration",
        "type": "string"
       },
       "cost_usd_mean": {
        "title": "Cost Usd Mean",
        "type": "number"
       },
       "different_roles": {
        "items": {
         "type": "string"
        },
        "title": "Different Roles",
        "type": "array"
       },
       "evaluators": {
        "additionalProperties": {
         "type": "string"
        },
        "title": "Evaluators",
        "type": "object"
       },
       "first_try_ratio": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "1 回目で関門を通った章の割合",
        "title": "First Try Ratio"
       },
       "input_tokens_mean": {
        "title": "Input Tokens Mean",
        "type": "number"
       },
       "measurements": {
        "$ref": "#/components/schemas/Measurements"
       },
       "model_lineup": {
        "title": "Model Lineup",
        "type": "string"
       },
       "models": {
        "additionalProperties": {
         "type": "string"
        },
        "title": "Models",
        "type": "object"
       },
       "output_tokens_mean": {
        "title": "Output Tokens Mean",
        "type": "number"
       },
       "overrides": {
        "additionalProperties": {
         "$ref": "#/components/schemas/Resolved"
        },
        "title": "Overrides",
        "type": "object"
       },
       "passed_ratio": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "関門を通った章の割合",
        "title": "Passed Ratio"
       },
       "scores": {
        "items": {
         "$ref": "#/components/schemas/CriterionScore"
        },
        "title": "Scores",
        "type": "array"
       },
       "simulate": {
        "title": "Simulate",
        "type": "boolean"
       },
       "writing_model": {
        "title": "Writing Model",
        "type": "string"
       }
      },
      "required": [
       "model_lineup",
       "writing_model",
       "books",
       "passed_ratio",
       "first_try_ratio",
       "attempts_per_passed",
       "input_tokens_mean",
       "output_tokens_mean",
       "cost_usd_mean",
       "agent_seconds_mean",
       "scores",
       "configuration",
       "simulate",
       "models",
       "overrides",
       "evaluators",
       "measurements",
       "different_roles"
      ],
      "title": "LineupComparison",
      "type": "object"
     },
     "LinkSummary": {
      "description": "URL（か検索語）ごとのまとめ。画面の一覧の 1 行。",
      "properties": {
       "books": {
        "description": "本をまたいだ一覧のときの本の ID",
        "items": {
         "type": "string"
        },
        "title": "Books",
        "type": "array"
       },
       "checked_on": {
        "default": "",
        "description": "references.tsv の確認日（いちばん新しいもの）",
        "title": "Checked On",
        "type": "string"
       },
       "cited": {
        "default": false,
        "description": "どれかの章の references.tsv に載っているか",
        "title": "Cited",
        "type": "boolean"
       },
       "cited_in": {
        "description": "引用した章",
        "items": {
         "type": "string"
        },
        "title": "Cited In",
        "type": "array"
       },
       "first_at": {
        "title": "First At",
        "type": "string"
       },
       "last_at": {
        "title": "Last At",
        "type": "string"
       },
       "last_detail": {
        "default": "",
        "title": "Last Detail",
        "type": "string"
       },
       "last_outcome": {
        "enum": [
         "取れた",
         "転送",
         "失敗",
         "空",
         "結果なし"
        ],
        "title": "Last Outcome",
        "type": "string"
       },
       "last_status": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Last Status"
       },
       "outcomes": {
        "additionalProperties": {
         "type": "integer"
        },
        "description": "結果ごとの回数",
        "title": "Outcomes",
        "type": "object"
       },
       "phases": {
        "items": {
         "type": "string"
        },
        "title": "Phases",
        "type": "array"
       },
       "places": {
        "description": "章・部・修正項目の ID",
        "items": {
         "type": "string"
        },
        "title": "Places",
        "type": "array"
       },
       "roles": {
        "items": {
         "type": "string"
        },
        "title": "Roles",
        "type": "array"
       },
       "target": {
        "title": "Target",
        "type": "string"
       },
       "title": {
        "default": "",
        "description": "references.tsv の題",
        "title": "Title",
        "type": "string"
       },
       "tool": {
        "enum": [
         "WebFetch",
         "WebSearch"
        ],
        "title": "Tool",
        "type": "string"
       },
       "visits": {
        "title": "Visits",
        "type": "integer"
       }
      },
      "required": [
       "tool",
       "target",
       "visits",
       "outcomes",
       "first_at",
       "last_at",
       "last_outcome",
       "last_detail",
       "last_status",
       "phases",
       "roles",
       "places",
       "books",
       "cited",
       "title",
       "checked_on",
       "cited_in"
      ],
      "title": "LinkSummary",
      "type": "object"
     },
     "LinkTotals": {
      "properties": {
       "cited": {
        "description": "references.tsv に載っている URL の数",
        "title": "Cited",
        "type": "integer"
       },
       "cited_unvisited": {
        "description": "引用したのに見に行った記録がない URL の数",
        "title": "Cited Unvisited",
        "type": "integer"
       },
       "fetches": {
        "description": "WebFetch を呼んだ回数",
        "title": "Fetches",
        "type": "integer"
       },
       "outcomes": {
        "$ref": "#/components/schemas/OutcomeCounts"
       },
       "searches": {
        "description": "WebSearch を呼んだ回数",
        "title": "Searches",
        "type": "integer"
       },
       "urls": {
        "description": "見に行った URL の種類",
        "title": "Urls",
        "type": "integer"
       }
      },
      "required": [
       "fetches",
       "searches",
       "urls",
       "outcomes",
       "cited",
       "cited_unvisited"
      ],
      "title": "LinkTotals",
      "type": "object"
     },
     "LinksView": {
      "description": "見に行ったリンクの一覧（画面の「参照したリンク」）。",
      "properties": {
       "books": {
        "description": "本をまたいだ一覧のときの本の ID。本ごとなら空",
        "items": {
         "type": "string"
        },
        "title": "Books",
        "type": "array"
       },
       "links": {
        "description": "URL か検索語ごと。新しく見に行った順",
        "items": {
         "$ref": "#/components/schemas/LinkSummary"
        },
        "title": "Links",
        "type": "array"
       },
       "phases": {
        "additionalProperties": {
         "type": "integer"
        },
        "description": "フェーズごとの呼び出しの回数（多い順）",
        "title": "Phases",
        "type": "object"
       },
       "roles": {
        "additionalProperties": {
         "type": "integer"
        },
        "description": "役ごとの呼び出しの回数（多い順）",
        "title": "Roles",
        "type": "object"
       },
       "totals": {
        "$ref": "#/components/schemas/LinkTotals"
       }
      },
      "required": [
       "books",
       "totals",
       "roles",
       "phases",
       "links"
      ],
      "title": "LinksView",
      "type": "object"
     },
     "LiveSpans": {
      "additionalProperties": false,
      "description": "開いているスパン（live.json）。",
      "properties": {
       "open_spans": {
        "items": {
         "$ref": "#/components/schemas/Span"
        },
        "title": "Open Spans",
        "type": "array"
       }
      },
      "required": [
       "open_spans"
      ],
      "title": "LiveSpans",
      "type": "object"
     },
     "LoginState": {
      "description": "ログインの状態の名前。",
      "enum": [
       "missing",
       "failed",
       "renew_soon",
       "ok"
      ],
      "title": "LoginState",
      "type": "string"
     },
     "LoopStart": {
      "additionalProperties": false,
      "properties": {
       "fresh": {
        "default": false,
        "description": "最初から動かす",
        "title": "Fresh",
        "type": "boolean"
       }
      },
      "title": "LoopStart",
      "type": "object"
     },
     "LoopStatus": {
      "additionalProperties": false,
      "description": "本の進行（ループ）。",
      "properties": {
       "alive": {
        "description": "ループのプロセスが動いているか",
        "title": "Alive",
        "type": "boolean"
       },
       "code_outdated": {
        "title": "Code Outdated",
        "type": "boolean"
       },
       "design_version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Design Version"
       },
       "desired": {
        "description": "動かしたいか（running・stopped・idle）",
        "enum": [
         "running",
         "stopped",
         "idle"
        ],
        "title": "Desired",
        "type": "string"
       },
       "graph": {
        "description": "見ているフェーズ",
        "title": "Graph",
        "type": "string"
       },
       "graph_label": {
        "title": "Graph Label",
        "type": "string"
       },
       "latest_run": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/LatestRun"
         },
         {
          "type": "null"
         }
        ]
       },
       "message": {
        "title": "Message",
        "type": "string"
       },
       "message_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "知らせの code（#466）",
        "title": "Message Code"
       },
       "message_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "知らせの値（phase・following はグラフの ID）",
        "title": "Message Values",
        "type": "object"
       },
       "next_graph": {
        "description": "次に Start したら始まるフェーズ",
        "title": "Next Graph",
        "type": "string"
       },
       "next_graph_label": {
        "title": "Next Graph Label",
        "type": "string"
       },
       "pid": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Pid"
       },
       "restarting": {
        "title": "Restarting",
        "type": "boolean"
       }
      },
      "required": [
       "desired",
       "alive",
       "pid",
       "latest_run",
       "graph",
       "graph_label",
       "next_graph",
       "next_graph_label",
       "design_version",
       "code_outdated",
       "restarting",
       "message",
       "message_code",
       "message_values"
      ],
      "title": "LoopStatus",
      "type": "object"
     },
     "Measurements": {
      "additionalProperties": false,
      "properties": {
       "agent_seconds": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Agent Seconds"
       },
       "first_pass_ratio": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "First Pass Ratio"
       },
       "input_tokens": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Input Tokens"
       },
       "output_tokens": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Output Tokens"
       },
       "recurrences": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Recurrences"
       },
       "revisions": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Revisions"
       }
      },
      "required": [
       "input_tokens",
       "output_tokens",
       "agent_seconds",
       "revisions",
       "recurrences",
       "first_pass_ratio"
      ],
      "title": "Measurements",
      "type": "object"
     },
     "ModelCatalog": {
      "additionalProperties": false,
      "properties": {
       "candidates": {
        "items": {
         "$ref": "#/components/schemas/Candidate"
        },
        "title": "Candidates",
        "type": "array"
       },
       "defaults": {
        "additionalProperties": {
         "additionalProperties": {
          "type": "string"
         },
         "type": "object"
        },
        "title": "Defaults",
        "type": "object"
       },
       "errors": {
        "additionalProperties": {
         "type": "string"
        },
        "title": "Errors",
        "type": "object"
       }
      },
      "required": [
       "candidates",
       "defaults",
       "errors"
      ],
      "title": "ModelCatalog",
      "type": "object"
     },
     "NewChapter": {
      "additionalProperties": false,
      "properties": {
       "after": {
        "title": "After",
        "type": "string"
       },
       "part_id": {
        "title": "Part Id",
        "type": "string"
       },
       "reason": {
        "title": "Reason",
        "type": "string"
       },
       "scope": {
        "title": "Scope",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "title",
       "part_id",
       "after",
       "scope",
       "reason"
      ],
      "title": "NewChapter",
      "type": "object"
     },
     "NoteRef": {
      "additionalProperties": false,
      "description": "メモの中に入った別のメモ（言い方の code と値。domain/node_notes.py。#470）。",
      "properties": {
       "code": {
        "title": "Code",
        "type": "string"
       },
       "values": {
        "additionalProperties": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "title": "Values",
        "type": "object"
       }
      },
      "required": [
       "code",
       "values"
      ],
      "title": "NoteRef",
      "type": "object"
     },
     "NoteValue": {
      "anyOf": [
       {
        "type": "string"
       },
       {
        "type": "integer"
       },
       {
        "type": "number"
       },
       {
        "type": "boolean"
       },
       {
        "$ref": "#/components/schemas/NoteRef"
       },
       {
        "items": {
         "$ref": "#/components/schemas/NoteValue"
        },
        "type": "array"
       },
       {
        "type": "null"
       }
      ]
     },
     "OutcomeCounts": {
      "description": "WebFetch の結果ごとの回数（domain/link_visits.py の LinkOutcome と同じ 5 つ）。",
      "properties": {
       "取れた": {
        "default": 0,
        "title": "取れた",
        "type": "integer"
       },
       "失敗": {
        "default": 0,
        "title": "失敗",
        "type": "integer"
       },
       "空": {
        "default": 0,
        "title": "空",
        "type": "integer"
       },
       "結果なし": {
        "default": 0,
        "title": "結果なし",
        "type": "integer"
       },
       "転送": {
        "default": 0,
        "title": "転送",
        "type": "integer"
       }
      },
      "required": [
       "取れた",
       "転送",
       "失敗",
       "空",
       "結果なし"
      ],
      "title": "OutcomeCounts",
      "type": "object"
     },
     "Place": {
      "additionalProperties": false,
      "description": "動いている実行の今のノード。",
      "properties": {
       "chapter_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "章の中なら章の ID",
        "title": "Chapter Id"
       },
       "graph": {
        "title": "Graph",
        "type": "string"
       },
       "label": {
        "description": "ノードの名前",
        "title": "Label",
        "type": "string"
       },
       "node": {
        "title": "Node",
        "type": "string"
       },
       "role": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "エージェントのノードなら役の名前",
        "title": "Role"
       }
      },
      "required": [
       "graph",
       "node",
       "label",
       "role",
       "chapter_id"
      ],
      "title": "Place",
      "type": "object"
     },
     "PlanDocument": {
      "additionalProperties": false,
      "properties": {
       "id": {
        "description": "design：設計書、issues：決めきれなかったこと、reviews：計画レビュー",
        "enum": [
         "design",
         "issues",
         "reviews"
        ],
        "title": "Id",
        "type": "string"
       },
       "markdown": {
        "title": "Markdown",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       },
       "updated_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Updated At"
       }
      },
      "required": [
       "id",
       "title",
       "markdown",
       "updated_at"
      ],
      "title": "PlanDocument",
      "type": "object"
     },
     "PlanDocuments": {
      "additionalProperties": false,
      "description": "計画の文書（あるものだけ。多くて 3 つなので区切らない）。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/PlanDocument"
        },
        "title": "Items",
        "type": "array"
       }
      },
      "required": [
       "items"
      ],
      "title": "PlanDocuments",
      "type": "object"
     },
     "Policy": {
      "additionalProperties": false,
      "properties": {
       "routes": {
        "default": [],
        "items": {
         "$ref": "#/components/schemas/Route"
        },
        "maxItems": 16,
        "title": "Routes",
        "type": "array"
       }
      },
      "title": "Policy",
      "type": "object"
     },
     "PreviewConditions": {
      "additionalProperties": false,
      "description": "テスト公開に出ている本のバージョンの、公開の条件（見せるだけで、公開は止めない）。",
      "properties": {
       "book_version": {
        "description": "そのリリースの本のバージョン",
        "title": "Book Version",
        "type": "string"
       },
       "criteria": {
        "items": {
         "$ref": "#/components/schemas/CriterionSummary"
        },
        "title": "Criteria",
        "type": "array"
       },
       "evaluator_version": {
        "description": "採点役と物差しの指紋",
        "title": "Evaluator Version",
        "type": "string"
       },
       "progress": {
        "$ref": "#/components/schemas/VersionProgress"
       },
       "release_id": {
        "description": "テスト公開に出ているリリース",
        "title": "Release Id",
        "type": "string"
       },
       "rubric": {
        "description": "使った物差しの名前",
        "title": "Rubric",
        "type": "string"
       }
      },
      "required": [
       "release_id",
       "book_version",
       "progress",
       "rubric",
       "evaluator_version",
       "criteria"
      ],
      "title": "PreviewConditions",
      "type": "object"
     },
     "ProblemDetails": {
      "description": "失敗の形（RFC 9457 に code と errors を足したもの）。",
      "properties": {
       "code": {
        "title": "Code",
        "type": "string"
       },
       "detail": {
        "title": "Detail",
        "type": "string"
       },
       "errors": {
        "anyOf": [
         {
          "items": {
           "$ref": "#/components/schemas/InvalidField"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "title": "Errors"
       },
       "status": {
        "title": "Status",
        "type": "integer"
       },
       "title": {
        "title": "Title",
        "type": "string"
       },
       "type": {
        "default": "about:blank",
        "title": "Type",
        "type": "string"
       }
      },
      "required": [
       "title",
       "status",
       "detail",
       "code",
       "type"
      ],
      "title": "ProblemDetails",
      "type": "object"
     },
     "ProblemSetInfo": {
      "additionalProperties": false,
      "properties": {
       "description": {
        "title": "Description",
        "type": "string"
       },
       "digest": {
        "description": "中身の指紋（SHA-256）。使ったバージョンは書き換えない",
        "title": "Digest",
        "type": "string"
       },
       "ref": {
        "description": "<id>@<バージョン>（例：git-basics@1）",
        "title": "Ref",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "ref",
       "title",
       "description",
       "digest"
      ],
      "title": "ProblemSetInfo",
      "type": "object"
     },
     "ProblemSetList": {
      "additionalProperties": false,
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/ProblemSetInfo"
        },
        "title": "Items",
        "type": "array"
       }
      },
      "required": [
       "items"
      ],
      "title": "ProblemSetList",
      "type": "object"
     },
     "PublishConditions": {
      "additionalProperties": false,
      "description": "「公開」で上げるものの条件。テスト公開にまだ何も出ていなければ preview は空。",
      "properties": {
       "preview": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/PreviewConditions"
         },
         {
          "type": "null"
         }
        ]
       }
      },
      "required": [
       "preview"
      ],
      "title": "PublishConditions",
      "type": "object"
     },
     "PublishFacts": {
      "additionalProperties": false,
      "description": "公開の先 1 つに今出ているもの（#101）。",
      "properties": {
       "book_version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "今出ている本のバージョン（記録の commit）",
        "title": "Book Version"
       },
       "changes_since": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "出したバージョンより新しい記録の数（公開したあとに直した数）",
        "title": "Changes Since"
       },
       "deployed_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "今出ているものを出した時刻（出していなければ null）",
        "title": "Deployed At"
       },
       "label": {
        "description": "テスト公開・公開",
        "title": "Label",
        "type": "string"
       },
       "target": {
        "$ref": "#/components/schemas/PublishTarget"
       }
      },
      "required": [
       "target",
       "label",
       "deployed_at",
       "book_version",
       "changes_since"
      ],
      "title": "PublishFacts",
      "type": "object"
     },
     "PublishRequest": {
      "additionalProperties": false,
      "properties": {
       "target": {
        "$ref": "#/components/schemas/PublishTarget",
        "description": "preview はテスト公開（本のバージョンからリリースを作り、preview ブランチに出す）、production は公開（テスト公開に出ているリリースを、作り直さずに main ブランチに上げる）"
       }
      },
      "required": [
       "target"
      ],
      "title": "PublishRequest",
      "type": "object"
     },
     "PublishSettings": {
      "additionalProperties": false,
      "description": "公開の設定（全部の本で共通）。",
      "properties": {
       "etag": {
        "description": "今の設定の印。PUT の If-Match に付ける",
        "title": "Etag",
        "type": "string"
       },
       "repo_url": {
        "description": "公開用リポジトリの URL（空なら公開できない）",
        "title": "Repo Url",
        "type": "string"
       },
       "site_url": {
        "description": "Cloudflare Pages のサイトの本番の URL（空でもよい）",
        "title": "Site Url",
        "type": "string"
       }
      },
      "required": [
       "repo_url",
       "site_url",
       "etag"
      ],
      "title": "PublishSettings",
      "type": "object"
     },
     "PublishSettingsUpdate": {
      "additionalProperties": false,
      "description": "公開の設定を丸ごと置き換える。",
      "properties": {
       "repo_url": {
        "description": "公開用リポジトリの URL",
        "maxLength": 2048,
        "title": "Repo Url",
        "type": "string"
       },
       "site_url": {
        "default": "",
        "description": "サイトの本番の URL",
        "maxLength": 2048,
        "title": "Site Url",
        "type": "string"
       }
      },
      "required": [
       "repo_url"
      ],
      "title": "PublishSettingsUpdate",
      "type": "object"
     },
     "PublishTarget": {
      "enum": [
       "preview",
       "production"
      ],
      "title": "PublishTarget",
      "type": "string"
     },
     "PublishedEvaluation": {
      "additionalProperties": false,
      "description": "公開の先に出ている本（実験の本なら最新の記録）を 1 回採点した結果。",
      "properties": {
       "book_version": {
        "description": "採点した本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "evaluator_version": {
        "description": "採点役と物差しの指紋。違えば点を比べない",
        "title": "Evaluator Version",
        "type": "string"
       },
       "release_id": {
        "description": "採点したリリース（約束 5）。実験の本は空",
        "title": "Release Id",
        "type": "string"
       },
       "rubric": {
        "description": "使った物差しの名前",
        "title": "Rubric",
        "type": "string"
       },
       "scores": {
        "items": {
         "$ref": "#/components/schemas/EvaluationScore"
        },
        "title": "Scores",
        "type": "array"
       },
       "target": {
        "enum": [
         "production",
         "preview",
         "experiment"
        ],
        "title": "Target",
        "type": "string"
       }
      },
      "required": [
       "target",
       "release_id",
       "book_version",
       "rubric",
       "evaluator_version",
       "scores"
      ],
      "title": "PublishedEvaluation",
      "type": "object"
     },
     "Question": {
      "additionalProperties": false,
      "description": "エージェントが人に聞くこと。",
      "properties": {
       "allow_other": {
        "description": "選択肢にない答えを書けるか",
        "title": "Allow Other",
        "type": "boolean"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "kind": {
        "description": "single：1 つ選ぶ、multiple：いくつも選ぶ、text：書く",
        "enum": [
         "single",
         "multiple",
         "text"
        ],
        "title": "Kind",
        "type": "string"
       },
       "options": {
        "items": {
         "type": "string"
        },
        "title": "Options",
        "type": "array"
       },
       "text": {
        "title": "Text",
        "type": "string"
       }
      },
      "required": [
       "id",
       "text",
       "kind",
       "options",
       "allow_other"
      ],
      "title": "Question",
      "type": "object"
     },
     "RequirementsChange": {
      "additionalProperties": false,
      "description": "設計書より新しい要件書のバージョンの、影響の見積もりと人の選択（#62）。",
      "properties": {
       "applied_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Applied At"
       },
       "assessed_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Assessed At"
       },
       "decided_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Decided At"
       },
       "decision": {
        "anyOf": [
         {
          "enum": [
           "partial",
           "whole"
          ],
          "type": "string"
         },
         {
          "const": "",
          "type": "string"
         }
        ],
        "description": "人の選択（まだなら空）",
        "title": "Decision"
       },
       "design_version": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Design Version"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "new_chapters": {
        "anyOf": [
         {
          "items": {
           "$ref": "#/components/schemas/NewChapter"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "title": "New Chapters"
       },
       "other": {
        "anyOf": [
         {
          "items": {
           "type": "string"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "description": "自動ではやらないこと",
        "title": "Other"
       },
       "previous": {
        "description": "設計書が元にしたバージョン（なければ 0）",
        "title": "Previous",
        "type": "integer"
       },
       "reason": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Reason"
       },
       "rewrite": {
        "anyOf": [
         {
          "items": {
           "$ref": "#/components/schemas/ChapterRewrite"
          },
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "title": "Rewrite"
       },
       "scope": {
        "anyOf": [
         {
          "enum": [
           "partial",
           "whole"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "見積もり役のおすすめ",
        "title": "Scope"
       },
       "started_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Started At"
       },
       "status": {
        "enum": [
         "assessing",
         "assessed",
         "failed",
         "applying",
         "apply_failed",
         "applied"
        ],
        "title": "Status",
        "type": "string"
       },
       "summary": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/ChangeApplied"
         },
         {
          "type": "null"
         }
        ]
       },
       "version": {
        "title": "Version",
        "type": "integer"
       }
      },
      "required": [
       "version",
       "previous",
       "status",
       "decision",
       "started_at",
       "assessed_at",
       "decided_at",
       "applied_at",
       "error",
       "scope",
       "reason",
       "rewrite",
       "new_chapters",
       "other",
       "design_version",
       "summary"
      ],
      "title": "RequirementsChange",
      "type": "object"
     },
     "RequirementsDocument": {
      "additionalProperties": {
       "$ref": "#/components/schemas/JsonValue"
      },
      "description": "要件書の中身（下書きと確定したバージョン）。\n\n項目の形は分野の設定が決める（GET /books/{book_id} の intake.schema にある JSON Schema）ので、\nAPI の型では決めない。サーバーは、その JSON Schema にない項目を捨てる。",
      "title": "RequirementsDocument",
      "type": "object"
     },
     "RequirementsProblem": {
      "additionalProperties": false,
      "description": "確定を止めている検査の結果 1 つ（#460）。画面は code と values から言語ごとに言い直す。",
      "properties": {
       "code": {
        "description": "missing（埋まっていない）や分野の設定が決めた code。other は文だけ",
        "title": "Code",
        "type": "string"
       },
       "text": {
        "description": "日本語の文",
        "title": "Text",
        "type": "string"
       },
       "values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "文に差し込む値（missing は field に項目の名前）",
        "title": "Values",
        "type": "object"
       }
      },
      "required": [
       "code",
       "values",
       "text"
      ],
      "title": "RequirementsProblem",
      "type": "object"
     },
     "RequirementsVersionContent": {
      "additionalProperties": false,
      "properties": {
       "committed_at": {
        "title": "Committed At",
        "type": "string"
       },
       "number": {
        "minimum": 1.0,
        "title": "Number",
        "type": "integer"
       },
       "requirements": {
        "$ref": "#/components/schemas/RequirementsDocument"
       }
      },
      "required": [
       "number",
       "committed_at",
       "requirements"
      ],
      "title": "RequirementsVersionContent",
      "type": "object"
     },
     "RequirementsVersionInfo": {
      "additionalProperties": false,
      "description": "確定した要件書のバージョン。",
      "properties": {
       "committed_at": {
        "title": "Committed At",
        "type": "string"
       },
       "number": {
        "minimum": 1.0,
        "title": "Number",
        "type": "integer"
       }
      },
      "required": [
       "number",
       "committed_at"
      ],
      "title": "RequirementsVersionInfo",
      "type": "object"
     },
     "RequirementsVersionPage": {
      "additionalProperties": false,
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/RequirementsVersionInfo"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "RequirementsVersionPage",
      "type": "object"
     },
     "Resolved": {
      "additionalProperties": false,
      "properties": {
       "choice": {
        "$ref": "#/components/schemas/Choice-Output"
       },
       "model_id": {
        "title": "Model Id",
        "type": "string"
       },
       "version": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Version"
       }
      },
      "required": [
       "choice",
       "model_id",
       "version"
      ],
      "title": "Resolved",
      "type": "object"
     },
     "ReviewFinding": {
      "additionalProperties": false,
      "description": "合格を止めた指摘 1 つ。",
      "properties": {
       "fix": {
        "description": "直し方",
        "title": "Fix",
        "type": "string"
       },
       "location": {
        "description": "場所（節・図・ファイルと行）",
        "title": "Location",
        "type": "string"
       },
       "problem": {
        "description": "何が問題か",
        "title": "Problem",
        "type": "string"
       }
      },
      "required": [
       "location",
       "problem",
       "fix"
      ],
      "title": "ReviewFinding",
      "type": "object"
     },
     "Revision": {
      "additionalProperties": false,
      "description": "修正項目。直すときは etag を If-Match に入れる。",
      "properties": {
       "ask": {
        "description": "2026-11-18 より前の振り分け役が、人に決めてほしいとしたこと（今は書かない）",
        "title": "Ask",
        "type": "string"
       },
       "attempts": {
        "description": "直すループが終えた試行の数",
        "title": "Attempts",
        "type": "integer"
       },
       "created_at": {
        "title": "Created At",
        "type": "string"
       },
       "editable": {
        "description": "人がページ・場所・頼み方を書き直せるか",
        "title": "Editable",
        "type": "boolean"
       },
       "etag": {
        "description": "今の印（直すときに If-Match に入れる）",
        "title": "Etag",
        "type": "string"
       },
       "history": {
        "items": {
         "$ref": "#/components/schemas/RevisionHistoryEntry"
        },
        "title": "History",
        "type": "array"
       },
       "id": {
        "title": "Id",
        "type": "string"
       },
       "judged": {
        "description": "振り分け役が見たか（読者と仕上げから届いた候補だけが使う）",
        "title": "Judged",
        "type": "boolean"
       },
       "kind": {
        "description": "fix：直す。rewrite：章を 1 つ、執筆役が書き直す",
        "enum": [
         "fix",
         "rewrite"
        ],
        "title": "Kind",
        "type": "string"
       },
       "location": {
        "description": "節の番号や、選んだ本文",
        "title": "Location",
        "type": "string"
       },
       "next_statuses": {
        "description": "人が移せる状態",
        "items": {
         "enum": [
          "candidate",
          "accepted",
          "declined"
         ],
         "type": "string"
        },
        "title": "Next Statuses",
        "type": "array"
       },
       "pages": {
        "description": "直すページの ID（ch05、appB、index など）",
        "items": {
         "type": "string"
        },
        "title": "Pages",
        "type": "array"
       },
       "problem": {
        "description": "何が問題か",
        "title": "Problem",
        "type": "string"
       },
       "quoted": {
        "description": "problem が読者の書いた文そのままか",
        "title": "Quoted",
        "type": "boolean"
       },
       "request": {
        "description": "どう直してほしいか",
        "title": "Request",
        "type": "string"
       },
       "rewrite_base_attempt": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "章を書き直す項目で、最初に書き直した章の試行の番号",
        "title": "Rewrite Base Attempt"
       },
       "source": {
        "description": "どこから来たか（あなた・チャット・読者・機械の検査・仕上げ）",
        "enum": [
         "human",
         "chat",
         "feedback",
         "check",
         "finish"
        ],
        "title": "Source",
        "type": "string"
       },
       "source_label": {
        "title": "Source Label",
        "type": "string"
       },
       "status": {
        "description": "候補・採用・見送りは人が、直し中・直した・要確認は直すループが付ける",
        "enum": [
         "candidate",
         "accepted",
         "fixing",
         "fixed",
         "needs_human",
         "declined"
        ],
        "title": "Status",
        "type": "string"
       },
       "status_label": {
        "title": "Status Label",
        "type": "string"
       },
       "updated_at": {
        "title": "Updated At",
        "type": "string"
       },
       "waiting": {
        "description": "要確認のうち、章が直るのを待っているだけか（直れば Evertome が続きを進める）",
        "title": "Waiting",
        "type": "boolean"
       }
      },
      "required": [
       "id",
       "source",
       "source_label",
       "status",
       "status_label",
       "kind",
       "pages",
       "location",
       "problem",
       "request",
       "quoted",
       "created_at",
       "updated_at",
       "attempts",
       "rewrite_base_attempt",
       "judged",
       "ask",
       "history",
       "editable",
       "next_statuses",
       "waiting",
       "etag"
      ],
      "title": "Revision",
      "type": "object"
     },
     "RevisionCounts": {
      "additionalProperties": false,
      "description": "状態ごとの数（一覧の区切りによらず、本の全部の修正項目を数える）。",
      "properties": {
       "accepted": {
        "title": "Accepted",
        "type": "integer"
       },
       "candidate": {
        "title": "Candidate",
        "type": "integer"
       },
       "declined": {
        "title": "Declined",
        "type": "integer"
       },
       "fixed": {
        "title": "Fixed",
        "type": "integer"
       },
       "fixing": {
        "title": "Fixing",
        "type": "integer"
       },
       "needs_human": {
        "title": "Needs Human",
        "type": "integer"
       }
      },
      "required": [
       "candidate",
       "accepted",
       "fixing",
       "fixed",
       "needs_human",
       "declined"
      ],
      "title": "RevisionCounts",
      "type": "object"
     },
     "RevisionCreate": {
      "additionalProperties": false,
      "description": "人が足す修正項目（はじめから採用）。kind が rewrite なら、pages は章か表紙を 1 つ。",
      "properties": {
       "kind": {
        "default": "fix",
        "enum": [
         "fix",
         "rewrite"
        ],
        "title": "Kind",
        "type": "string"
       },
       "location": {
        "default": "",
        "description": "節の番号や、選んだ本文",
        "maxLength": 10000,
        "title": "Location",
        "type": "string"
       },
       "pages": {
        "description": "直すページの ID",
        "items": {
         "maxLength": 64,
         "minLength": 1,
         "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
         "type": "string"
        },
        "minItems": 1,
        "title": "Pages",
        "type": "array"
       },
       "problem": {
        "description": "何が問題か",
        "maxLength": 10000,
        "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
        "title": "Problem",
        "type": "string"
       },
       "request": {
        "default": "",
        "description": "どう直してほしいか",
        "maxLength": 10000,
        "title": "Request",
        "type": "string"
       }
      },
      "required": [
       "pages",
       "problem"
      ],
      "title": "RevisionCreate",
      "type": "object"
     },
     "RevisionHistoryEntry": {
      "additionalProperties": false,
      "properties": {
       "event": {
        "description": "足した・採用・見送り・書き直し・直した など",
        "title": "Event",
        "type": "string"
       },
       "event_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "出来事の code（added・状態の名前・rewrite）。読めない前の記録は null（#466）",
        "title": "Event Code"
       },
       "event_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "出来事の値（added は source）",
        "title": "Event Values",
        "type": "object"
       },
       "note": {
        "title": "Note",
        "type": "string"
       },
       "note_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "決まった文のメモの code（attempt・judged_accepted など）。中身のメモは null",
        "title": "Note Code"
       },
       "note_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "メモの値（attempt は number、判断は reason）",
        "title": "Note Values",
        "type": "object"
       },
       "time": {
        "title": "Time",
        "type": "string"
       }
      },
      "required": [
       "time",
       "event",
       "note",
       "event_code",
       "event_values",
       "note_code",
       "note_values"
      ],
      "title": "RevisionHistoryEntry",
      "type": "object"
     },
     "RevisionPage": {
      "additionalProperties": false,
      "description": "修正項目の一覧の 1 ページ（古い順）。",
      "properties": {
       "counts": {
        "$ref": "#/components/schemas/RevisionCounts"
       },
       "items": {
        "items": {
         "$ref": "#/components/schemas/Revision"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次のページの cursor",
        "title": "Next Cursor"
       },
       "pages": {
        "description": "修正項目で選べるページ（設計書がなければ空）",
        "items": {
         "$ref": "#/components/schemas/RevisionTarget"
        },
        "title": "Pages",
        "type": "array"
       }
      },
      "required": [
       "items",
       "next_cursor",
       "counts",
       "pages"
      ],
      "title": "RevisionPage",
      "type": "object"
     },
     "RevisionSummary": {
      "additionalProperties": false,
      "properties": {
       "counts": {
        "$ref": "#/components/schemas/RevisionCounts"
       },
       "unjudged": {
        "description": "振り分け役がまだ見ていない候補",
        "title": "Unjudged",
        "type": "integer"
       },
       "yours": {
        "description": "あなたの判断待ち",
        "title": "Yours",
        "type": "integer"
       }
      },
      "required": [
       "counts",
       "unjudged",
       "yours"
      ],
      "title": "RevisionSummary",
      "type": "object"
     },
     "RevisionTarget": {
      "additionalProperties": false,
      "description": "修正項目で選べるページ（表紙・章・付録）。",
      "properties": {
       "id": {
        "title": "Id",
        "type": "string"
       },
       "kind": {
        "description": "表紙・章・付録（#440）",
        "enum": [
         "cover",
         "chapter",
         "appendix"
        ],
        "title": "Kind",
        "type": "string"
       },
       "label": {
        "description": "日本語の名前（表紙、第 1 章と題、付録 A と題）",
        "title": "Label",
        "type": "string"
       },
       "number": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "章の番号（1 から）か付録の文字（A から）。表紙は null",
        "title": "Number"
       },
       "title": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "章・付録の題（本の中身）。表紙は null",
        "title": "Title"
       }
      },
      "required": [
       "id",
       "label",
       "kind",
       "number",
       "title"
      ],
      "title": "RevisionTarget",
      "type": "object"
     },
     "RevisionUpdate": {
      "additionalProperties": false,
      "description": "送った項目だけを変える。中身を書き直してから状態を移す（全部を確かめてから 1 回で書く）。",
      "properties": {
       "location": {
        "anyOf": [
         {
          "maxLength": 10000,
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Location"
       },
       "note": {
        "default": "",
        "description": "状態を移す理由（経過に残す）",
        "maxLength": 10000,
        "title": "Note",
        "type": "string"
       },
       "pages": {
        "anyOf": [
         {
          "items": {
           "maxLength": 64,
           "minLength": 1,
           "pattern": "[^\\s\\x00-\\x1f\\x7f-\\x9f]",
           "type": "string"
          },
          "minItems": 1,
          "type": "array"
         },
         {
          "type": "null"
         }
        ],
        "title": "Pages"
       },
       "request": {
        "anyOf": [
         {
          "maxLength": 10000,
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Request"
       },
       "status": {
        "anyOf": [
         {
          "enum": [
           "candidate",
           "accepted",
           "declined"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "移す先（採用・見送り・候補に戻す。要確認から採用でやり直す）",
        "title": "Status"
       }
      },
      "title": "RevisionUpdate",
      "type": "object"
     },
     "RoleDescription": {
      "additionalProperties": false,
      "description": "エージェントの役（関数は名前だけ）。",
      "properties": {
       "allowed_tools": {
        "items": {
         "type": "string"
        },
        "title": "Allowed Tools",
        "type": "array"
       },
       "description": {
        "title": "Description",
        "type": "string"
       },
       "max_budget_usd": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "title": "Max Budget Usd"
       },
       "max_turns": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "title": "Max Turns"
       },
       "model": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Model"
       },
       "name": {
        "title": "Name",
        "type": "string"
       },
       "output_handler": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Output Handler"
       },
       "output_schema": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "構造化した出力の型の名前",
        "title": "Output Schema"
       },
       "permission_mode": {
        "title": "Permission Mode",
        "type": "string"
       },
       "prompt": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Prompt"
       },
       "protected_paths": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Protected Paths"
       },
       "required_skills": {
        "items": {
         "type": "string"
        },
        "title": "Required Skills",
        "type": "array"
       },
       "sandbox": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/RoleSandbox"
         },
         {
          "type": "null"
         }
        ]
       },
       "setting_sources": {
        "items": {
         "type": "string"
        },
        "title": "Setting Sources",
        "type": "array"
       },
       "shared_paths": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Shared Paths"
       },
       "skills": {
        "items": {
         "type": "string"
        },
        "title": "Skills",
        "type": "array"
       }
      },
      "required": [
       "name",
       "description",
       "allowed_tools",
       "skills",
       "required_skills",
       "protected_paths",
       "shared_paths",
       "output_schema",
       "output_handler",
       "prompt",
       "model",
       "max_turns",
       "max_budget_usd",
       "setting_sources",
       "permission_mode",
       "sandbox"
      ],
      "title": "RoleDescription",
      "type": "object"
     },
     "RoleSandbox": {
      "additionalProperties": false,
      "description": "Bash を閉じ込めて動かす設定（コードを動かす役だけ）。",
      "properties": {
       "allowed_domains": {
        "items": {
         "type": "string"
        },
        "title": "Allowed Domains",
        "type": "array"
       },
       "enabled": {
        "title": "Enabled",
        "type": "boolean"
       },
       "extra_domains": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "文脈によって通信先を足す関数の名前（前のバージョンの記録にはない）",
        "title": "Extra Domains"
       }
      },
      "required": [
       "enabled",
       "allowed_domains",
       "extra_domains"
      ],
      "title": "RoleSandbox",
      "type": "object"
     },
     "RollbackRequest": {
      "additionalProperties": false,
      "properties": {
       "release_id": {
        "description": "戻す先のリリース（前にその公開の先に出したもの。GET /books/{id}/deployments）",
        "pattern": "^[0-9a-f]{64}$",
        "title": "Release Id",
        "type": "string"
       },
       "target": {
        "$ref": "#/components/schemas/PublishTarget",
        "description": "戻す公開の先"
       }
      },
      "required": [
       "target",
       "release_id"
      ],
      "title": "RollbackRequest",
      "type": "object"
     },
     "RoundReview": {
      "additionalProperties": false,
      "description": "検査役の判定かコードの検証の結果。",
      "properties": {
       "errors": {
        "description": "合格を止めた指摘",
        "items": {
         "$ref": "#/components/schemas/ReviewFinding"
        },
        "title": "Errors",
        "type": "array"
       },
       "passed": {
        "title": "Passed",
        "type": "boolean"
       },
       "summary": {
        "description": "要約（ないときは空）",
        "title": "Summary",
        "type": "string"
       }
      },
      "required": [
       "passed",
       "summary",
       "errors"
      ],
      "title": "RoundReview",
      "type": "object"
     },
     "Route": {
      "additionalProperties": false,
      "properties": {
       "kind": {
        "enum": [
         "web",
         "rag",
         "mcp"
        ],
        "title": "Kind",
        "type": "string"
       },
       "mode": {
        "default": "exact",
        "enum": [
         "exact",
         "tree",
         "host",
         "subdomains"
        ],
        "title": "Mode",
        "type": "string"
       },
       "target": {
        "maxLength": 512,
        "minLength": 1,
        "title": "Target",
        "type": "string"
       },
       "tool": {
        "default": "",
        "title": "Tool",
        "type": "string"
       },
       "uri": {
        "default": "",
        "title": "Uri",
        "type": "string"
       }
      },
      "required": [
       "kind",
       "target"
      ],
      "title": "Route",
      "type": "object"
     },
     "RunDetail": {
      "additionalProperties": false,
      "description": "実行の概要。stream の run・checkpoint・live・domain のイベントは、それぞれの項目の形。",
      "properties": {
       "checkpoint": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/Checkpoint"
         },
         {
          "type": "null"
         }
        ]
       },
       "domain": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/DomainTable"
         },
         {
          "type": "null"
         }
        ]
       },
       "graph": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/GraphCatalog"
         },
         {
          "type": "null"
         }
        ]
       },
       "live": {
        "anyOf": [
         {
          "$ref": "#/components/schemas/LiveSpans"
         },
         {
          "type": "null"
         }
        ]
       },
       "run": {
        "$ref": "#/components/schemas/RunRecord"
       }
      },
      "required": [
       "run",
       "graph",
       "checkpoint",
       "live",
       "domain"
      ],
      "title": "RunDetail",
      "type": "object"
     },
     "RunListItem": {
      "additionalProperties": false,
      "properties": {
       "ended_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Ended At"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "graph": {
        "description": "入口のグラフの名前",
        "title": "Graph",
        "type": "string"
       },
       "graph_version": {
        "title": "Graph Version",
        "type": "string"
       },
       "outcome": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "入口のグラフが終わったノードの名前",
        "title": "Outcome"
       },
       "resumed_at": {
        "description": "再開した時刻",
        "items": {
         "type": "string"
        },
        "title": "Resumed At",
        "type": "array"
       },
       "run_id": {
        "title": "Run Id",
        "type": "string"
       },
       "started_at": {
        "title": "Started At",
        "type": "string"
       },
       "status": {
        "enum": [
         "running",
         "waiting",
         "completed",
         "stopped",
         "paused",
         "failed"
        ],
        "title": "Status",
        "type": "string"
       },
       "totals": {
        "$ref": "#/components/schemas/RunTotals"
       },
       "updated_at": {
        "title": "Updated At",
        "type": "string"
       },
       "wait_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけの code（quota_reset・quota_unknown・blocked・network・retry_after・too_many_waits・too_far。#466）",
        "title": "Wait Code"
       },
       "wait_reason": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけ（日本語の文）",
        "title": "Wait Reason"
       },
       "wait_until": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "利用枠が戻る時刻（待っているとき）",
        "title": "Wait Until"
       },
       "wait_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "待つわけの値",
        "title": "Wait Values",
        "type": "object"
       }
      },
      "required": [
       "run_id",
       "graph",
       "graph_version",
       "status",
       "started_at",
       "updated_at",
       "ended_at",
       "outcome",
       "error",
       "wait_until",
       "wait_reason",
       "wait_code",
       "wait_values",
       "resumed_at",
       "totals"
      ],
      "title": "RunListItem",
      "type": "object"
     },
     "RunMetrics": {
      "additionalProperties": false,
      "description": "spans.jsonl から集計した数（記録は別に持たない）。",
      "properties": {
       "by_context": {
        "additionalProperties": {
         "additionalProperties": {
          "$ref": "#/components/schemas/UsageBucket"
         },
         "type": "object"
        },
        "description": "文脈の項目（章の ID など）の名前 → 値ごと",
        "title": "By Context",
        "type": "object"
       },
       "by_node": {
        "additionalProperties": {
         "$ref": "#/components/schemas/UsageBucket"
        },
        "description": "「グラフ:ノード」ごと",
        "title": "By Node",
        "type": "object"
       },
       "by_role": {
        "additionalProperties": {
         "$ref": "#/components/schemas/UsageBucket"
        },
        "description": "役の名前ごと",
        "title": "By Role",
        "type": "object"
       },
       "edges": {
        "additionalProperties": {
         "type": "integer"
        },
        "description": "エッジ（「元→先」）ごとの通った回数",
        "title": "Edges",
        "type": "object"
       },
       "outcomes": {
        "additionalProperties": {
         "additionalProperties": {
          "type": "integer"
         },
         "type": "object"
        },
        "description": "「グラフ:ノード」→ 結果の札ごとの回数",
        "title": "Outcomes",
        "type": "object"
       },
       "skills": {
        "additionalProperties": {
         "$ref": "#/components/schemas/SkillUse"
        },
        "description": "役の名前ごと",
        "title": "Skills",
        "type": "object"
       },
       "tools": {
        "additionalProperties": {
         "$ref": "#/components/schemas/UsageBucket"
        },
        "description": "道具の名前ごと",
        "title": "Tools",
        "type": "object"
       },
       "totals": {
        "$ref": "#/components/schemas/RunTotals"
       },
       "waits": {
        "additionalProperties": {
         "type": "number"
        },
        "description": "利用枠の種類ごとの待ち時間（秒）",
        "title": "Waits",
        "type": "object"
       }
      },
      "required": [
       "totals",
       "by_role",
       "by_node",
       "by_context",
       "tools",
       "waits",
       "outcomes",
       "skills",
       "edges"
      ],
      "title": "RunMetrics",
      "type": "object"
     },
     "RunPage": {
      "additionalProperties": false,
      "description": "実行の一覧の 1 ページ（新しく始めた順）。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/RunListItem"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次に cursor に渡す値",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "RunPage",
      "type": "object"
     },
     "RunRecord": {
      "additionalProperties": false,
      "description": "実行 1 回の記録（run.json）。",
      "properties": {
       "ended_at": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Ended At"
       },
       "error": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Error"
       },
       "graph": {
        "description": "入口のグラフの名前",
        "title": "Graph",
        "type": "string"
       },
       "graph_version": {
        "title": "Graph Version",
        "type": "string"
       },
       "outcome": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "入口のグラフが終わったノードの名前",
        "title": "Outcome"
       },
       "resumed_at": {
        "description": "再開した時刻",
        "items": {
         "type": "string"
        },
        "title": "Resumed At",
        "type": "array"
       },
       "run_id": {
        "title": "Run Id",
        "type": "string"
       },
       "started_at": {
        "title": "Started At",
        "type": "string"
       },
       "status": {
        "enum": [
         "running",
         "waiting",
         "completed",
         "stopped",
         "paused",
         "failed"
        ],
        "title": "Status",
        "type": "string"
       },
       "updated_at": {
        "title": "Updated At",
        "type": "string"
       },
       "wait_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけの code（quota_reset・quota_unknown・blocked・network・retry_after・too_many_waits・too_far。#466）",
        "title": "Wait Code"
       },
       "wait_reason": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけ（日本語の文）",
        "title": "Wait Reason"
       },
       "wait_until": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "利用枠が戻る時刻（待っているとき）",
        "title": "Wait Until"
       },
       "wait_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "待つわけの値",
        "title": "Wait Values",
        "type": "object"
       }
      },
      "required": [
       "run_id",
       "graph",
       "graph_version",
       "status",
       "started_at",
       "updated_at",
       "ended_at",
       "outcome",
       "error",
       "wait_until",
       "wait_reason",
       "wait_code",
       "wait_values",
       "resumed_at"
      ],
      "title": "RunRecord",
      "type": "object"
     },
     "RunTotals": {
      "additionalProperties": false,
      "description": "実行全体の合計（トークンと額はエージェントのスパンだけを数える）。",
      "properties": {
       "cache_creation_tokens": {
        "description": "入力のうちキャッシュに書いた分",
        "title": "Cache Creation Tokens",
        "type": "integer"
       },
       "cache_read_tokens": {
        "description": "入力のうちキャッシュから読んだ分",
        "title": "Cache Read Tokens",
        "type": "integer"
       },
       "cost_usd": {
        "description": "API に換算した額（ドル）",
        "title": "Cost Usd",
        "type": "number"
       },
       "count": {
        "description": "スパンの数",
        "title": "Count",
        "type": "integer"
       },
       "errors": {
        "description": "失敗・拒否で終わったスパンの数",
        "title": "Errors",
        "type": "integer"
       },
       "input_tokens": {
        "description": "入力トークン（キャッシュの分を含む）",
        "title": "Input Tokens",
        "type": "integer"
       },
       "output_tokens": {
        "title": "Output Tokens",
        "type": "integer"
       },
       "seconds": {
        "description": "かかった時間の合計（秒）",
        "title": "Seconds",
        "type": "number"
       },
       "wait_seconds": {
        "description": "利用枠の待ちにかかった時間（秒）",
        "title": "Wait Seconds",
        "type": "number"
       }
      },
      "required": [
       "count",
       "seconds",
       "cost_usd",
       "errors",
       "input_tokens",
       "output_tokens",
       "cache_read_tokens",
       "cache_creation_tokens",
       "wait_seconds"
      ],
      "title": "RunTotals",
      "type": "object"
     },
     "ScoreLabel": {
      "enum": [
       "pass",
       "fail",
       "needs_human"
      ],
      "title": "ScoreLabel",
      "type": "string"
     },
     "ScorePoint": {
      "additionalProperties": false,
      "description": "採点の 1 回・物差しの項目 1 つの、本全体のまとめ（点の推移の 1 点。#506）。",
      "properties": {
       "book_version": {
        "description": "採点した本のバージョン",
        "title": "Book Version",
        "type": "string"
       },
       "chapters": {
        "description": "採点した章の数",
        "minimum": 0.0,
        "title": "Chapters",
        "type": "integer"
       },
       "finished_at": {
        "title": "Finished At",
        "type": "string"
       },
       "mean_score": {
        "anyOf": [
         {
          "type": "number"
         },
         {
          "type": "null"
         }
        ],
        "description": "点が付いた章の平均（0〜1）。なければ null",
        "title": "Mean Score"
       },
       "name": {
        "description": "物差しの項目",
        "title": "Name",
        "type": "string"
       },
       "passed": {
        "description": "合格した章の数",
        "minimum": 0.0,
        "title": "Passed",
        "type": "integer"
       },
       "rubric": {
        "description": "使った物差しの名前",
        "title": "Rubric",
        "type": "string"
       },
       "run_id": {
        "title": "Run Id",
        "type": "string"
       },
       "scored": {
        "description": "点が付いた章の数（needs_human は数えない）",
        "minimum": 0.0,
        "title": "Scored",
        "type": "integer"
       }
      },
      "required": [
       "run_id",
       "rubric",
       "name",
       "finished_at",
       "book_version",
       "chapters",
       "scored",
       "passed",
       "mean_score"
      ],
      "title": "ScorePoint",
      "type": "object"
     },
     "ScoreTrend": {
      "additionalProperties": false,
      "description": "本の採点の記録を、採点の 1 回 × 物差しの項目ごとにまとめたもの（終えた順）。",
      "properties": {
       "points": {
        "items": {
         "$ref": "#/components/schemas/ScorePoint"
        },
        "title": "Points",
        "type": "array"
       }
      },
      "required": [
       "points"
      ],
      "title": "ScoreTrend",
      "type": "object"
     },
     "ServerInfo": {
      "additionalProperties": false,
      "description": "サーバーの様子。入口は起動時に api_version を見て、合わなければ更新を促す。",
      "properties": {
       "api_version": {
        "description": "API のバージョン（/api/v1 の中の小さなバージョン）",
        "title": "Api Version",
        "type": "string"
       },
       "books_dir": {
        "description": "本を置くフォルダ",
        "title": "Books Dir",
        "type": "string"
       },
       "code_outdated": {
        "description": "道具を更新したあと、サーバーが古いコードのまま動いているか（起こし直し方は動かしている場所で違うので、API では返さない）",
        "title": "Code Outdated",
        "type": "boolean"
       },
       "started_at": {
        "description": "サーバーを起こした時刻（UNIX 時刻）",
        "title": "Started At",
        "type": "number"
       },
       "worker_running": {
        "description": "仕事（202 で受け付けた長い処理）を動かすワーカーが動いているか。動いていなければ、受け付けた仕事は待ったまま進まない（#270）",
        "title": "Worker Running",
        "type": "boolean"
       }
      },
      "required": [
       "api_version",
       "books_dir",
       "started_at",
       "code_outdated",
       "worker_running"
      ],
      "title": "ServerInfo",
      "type": "object"
     },
     "SessionInfo": {
      "additionalProperties": false,
      "description": "今の要求がだれか。",
      "properties": {
       "client_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "どの入口のクライアントか",
        "title": "Client Id"
       },
       "kind": {
        "description": "token：提供元のトークン、local：この Mac の上の画面",
        "enum": [
         "token",
         "local"
        ],
        "title": "Kind",
        "type": "string"
       },
       "scopes": {
        "items": {
         "enum": [
          "read",
          "operate",
          "admin"
         ],
         "type": "string"
        },
        "title": "Scopes",
        "type": "array"
       },
       "subject": {
        "description": "人（かクライアント）の ID。この Mac の画面は local-screen",
        "title": "Subject",
        "type": "string"
       }
      },
      "required": [
       "subject",
       "client_id",
       "scopes",
       "kind"
      ],
      "title": "SessionInfo",
      "type": "object"
     },
     "SessionLog": {
      "additionalProperties": false,
      "properties": {
       "entries": {
        "description": "終わりから tail 行",
        "items": {
         "$ref": "#/components/schemas/SessionLogEntry"
        },
        "title": "Entries",
        "type": "array"
       }
      },
      "required": [
       "entries"
      ],
      "title": "SessionLog",
      "type": "object"
     },
     "SessionLogEntry": {
      "additionalProperties": {
       "$ref": "#/components/schemas/JsonValue"
      },
      "description": "セッションのログの 1 行（Claude Agent SDK のメッセージそのもの）。\n\n形は SDK が決めるので、ここでは決めない（自由な形）。",
      "title": "SessionLogEntry",
      "type": "object"
     },
     "SkillUse": {
      "additionalProperties": false,
      "properties": {
       "configured": {
        "description": "役に設定したスキル",
        "items": {
         "type": "string"
        },
        "title": "Configured",
        "type": "array"
       },
       "loaded": {
        "description": "セッションが読み込んだスキル",
        "items": {
         "type": "string"
        },
        "title": "Loaded",
        "type": "array"
       },
       "used": {
        "description": "実際に使ったスキル",
        "items": {
         "type": "string"
        },
        "title": "Used",
        "type": "array"
       }
      },
      "required": [
       "configured",
       "loaded",
       "used"
      ],
      "title": "SkillUse",
      "type": "object"
     },
     "SkippedBook": {
      "additionalProperties": false,
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "reason": {
        "title": "Reason",
        "type": "string"
       }
      },
      "required": [
       "book_id",
       "reason"
      ],
      "title": "SkippedBook",
      "type": "object"
     },
     "Span": {
      "additionalProperties": false,
      "description": "トレースの 1 区間（ノード・エージェント・道具・待ち）。\n\nトレースは仕事の単位（章の 1 試行など）で分かれる（#348）。単位の頭のスパンの\nparent_span_id は、それを呼んだ実行のノード（別のトレース）を指し、links でも両方向につなぐ。",
      "properties": {
       "attributes": {
        "additionalProperties": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "type": "integer"
          },
          {
           "type": "number"
          },
          {
           "type": "boolean"
          },
          {
           "items": {
            "type": "string"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "integer"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "number"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "boolean"
           },
           "type": "array"
          },
          {
           "type": "null"
          }
         ]
        },
        "description": "graphloop.* と gen_ai.* の属性",
        "title": "Attributes",
        "type": "object"
       },
       "end_time": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ開いていれば null",
        "title": "End Time"
       },
       "events": {
        "items": {
         "$ref": "#/components/schemas/SpanEvent"
        },
        "title": "Events",
        "type": "array"
       },
       "links": {
        "description": "ほかのトレースのスパンへのリンク（仕事の単位と、それを呼んだノード）",
        "items": {
         "$ref": "#/components/schemas/SpanLink"
        },
        "title": "Links",
        "type": "array"
       },
       "name": {
        "title": "Name",
        "type": "string"
       },
       "parent_span_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "title": "Parent Span Id"
       },
       "span_id": {
        "title": "Span Id",
        "type": "string"
       },
       "start_time": {
        "title": "Start Time",
        "type": "string"
       },
       "status": {
        "anyOf": [
         {
          "enum": [
           "ok",
           "error",
           "interrupted",
           "denied"
          ],
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ開いていれば null",
        "title": "Status"
       },
       "trace_id": {
        "description": "トレースの ID（仕事の単位ごと）",
        "title": "Trace Id",
        "type": "string"
       }
      },
      "required": [
       "trace_id",
       "span_id",
       "parent_span_id",
       "name",
       "start_time",
       "end_time",
       "status",
       "attributes",
       "events",
       "links"
      ],
      "title": "Span",
      "type": "object"
     },
     "SpanEvent": {
      "additionalProperties": false,
      "properties": {
       "attributes": {
        "additionalProperties": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "type": "integer"
          },
          {
           "type": "number"
          },
          {
           "type": "boolean"
          },
          {
           "items": {
            "type": "string"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "integer"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "number"
           },
           "type": "array"
          },
          {
           "items": {
            "type": "boolean"
           },
           "type": "array"
          },
          {
           "type": "null"
          }
         ]
        },
        "title": "Attributes",
        "type": "object"
       },
       "name": {
        "title": "Name",
        "type": "string"
       },
       "time": {
        "title": "Time",
        "type": "string"
       }
      },
      "required": [
       "name",
       "time",
       "attributes"
      ],
      "title": "SpanEvent",
      "type": "object"
     },
     "SpanLink": {
      "additionalProperties": false,
      "description": "ほかのトレースのスパンへのリンク。",
      "properties": {
       "span_id": {
        "title": "Span Id",
        "type": "string"
       },
       "trace_id": {
        "title": "Trace Id",
        "type": "string"
       }
      },
      "required": [
       "trace_id",
       "span_id"
      ],
      "title": "SpanLink",
      "type": "object"
     },
     "SpanPage": {
      "additionalProperties": false,
      "description": "スパンの 1 ページ（記録した順）。\n\nスパンは追記だけで増え続けるので、next_cursor はいつも返す（続きを読む位置）。\n今ある分を読み切ったかは has_more で分かる。",
      "properties": {
       "has_more": {
        "description": "今あるスパンがまだ残っているか",
        "title": "Has More",
        "type": "boolean"
       },
       "items": {
        "items": {
         "$ref": "#/components/schemas/Span"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "description": "次に cursor に渡す値（ここまで読んだ位置）",
        "title": "Next Cursor",
        "type": "string"
       }
      },
      "required": [
       "items",
       "next_cursor",
       "has_more"
      ],
      "title": "SpanPage",
      "type": "object"
     },
     "StatusBoard": {
      "additionalProperties": false,
      "description": "本をまたいだ状態。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/BookStatusRow"
        },
        "title": "Items",
        "type": "array"
       },
       "your_turn": {
        "description": "全部の本のあなたの番の数（絞り込みにかかわらない）",
        "title": "Your Turn",
        "type": "integer"
       }
      },
      "required": [
       "items",
       "your_turn"
      ],
      "title": "StatusBoard",
      "type": "object"
     },
     "TraceDetail": {
      "additionalProperties": false,
      "description": "単位 1 つ：要約・スパン（頭と入れ子、始めた順）・章の試行なら周ごとの判定。",
      "properties": {
       "rounds": {
        "description": "この試行の周ごとの判定（章の試行だけ）",
        "items": {
         "$ref": "#/components/schemas/ChapterRound"
        },
        "title": "Rounds",
        "type": "array"
       },
       "spans": {
        "description": "終わったものと開いているもの。開いていれば end_time は null",
        "items": {
         "$ref": "#/components/schemas/Span"
        },
        "title": "Spans",
        "type": "array"
       },
       "trace": {
        "$ref": "#/components/schemas/TraceItem"
       }
      },
      "required": [
       "trace",
       "spans",
       "rounds"
      ],
      "title": "TraceDetail",
      "type": "object"
     },
     "TraceItem": {
      "additionalProperties": false,
      "description": "仕事の単位 1 つ（章の 1 試行・修正項目の 1 試行）の要約。",
      "properties": {
       "attempt": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "試行の番号（分からなければ null）",
        "title": "Attempt"
       },
       "book_id": {
        "description": "本の ID",
        "title": "Book Id",
        "type": "string"
       },
       "book_name": {
        "description": "本の題",
        "title": "Book Name",
        "type": "string"
       },
       "chapter_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "章の ID（分からなければ null）",
        "title": "Chapter Id"
       },
       "end_time": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "まだ動いていれば null",
        "title": "End Time"
       },
       "id": {
        "description": "単位の ID（頭のスパンの ID）",
        "title": "Id",
        "type": "string"
       },
       "label": {
        "description": "画面に出す名前（例：ch02 の試行 1）",
        "title": "Label",
        "type": "string"
       },
       "result": {
        "description": "合格・不合格・動いている・止めた・失敗",
        "enum": [
         "passed",
         "failed",
         "running",
         "stopped",
         "error"
        ],
        "title": "Result",
        "type": "string"
       },
       "revision_id": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "修正項目の ID（修正項目の試行だけ）",
        "title": "Revision Id"
       },
       "roles": {
        "description": "動いた役",
        "items": {
         "type": "string"
        },
        "title": "Roles",
        "type": "array"
       },
       "rounds": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "使った周の数（分からなければ null）",
        "title": "Rounds"
       },
       "run_id": {
        "description": "単位を動かした実行",
        "title": "Run Id",
        "type": "string"
       },
       "span_count": {
        "description": "スパンの数",
        "minimum": 1.0,
        "title": "Span Count",
        "type": "integer"
       },
       "start_time": {
        "title": "Start Time",
        "type": "string"
       },
       "trace_id": {
        "description": "トレースの ID（#348 より前の記録では実行のトレース）",
        "title": "Trace Id",
        "type": "string"
       },
       "unit": {
        "description": "単位のグラフの名前（chapter・revision）",
        "title": "Unit",
        "type": "string"
       }
      },
      "required": [
       "id",
       "book_id",
       "book_name",
       "run_id",
       "trace_id",
       "unit",
       "label",
       "chapter_id",
       "revision_id",
       "attempt",
       "rounds",
       "result",
       "roles",
       "start_time",
       "end_time",
       "span_count"
      ],
      "title": "TraceItem",
      "type": "object"
     },
     "TracePage": {
      "additionalProperties": false,
      "description": "単位の一覧の 1 ページ（新しく始めた順）。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/TraceItem"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次に cursor に渡す値",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "TracePage",
      "type": "object"
     },
     "UsageBucket": {
      "additionalProperties": false,
      "description": "スパンをまとめた数（エージェント・ノード・道具ごとなど）。",
      "properties": {
       "cache_creation_tokens": {
        "description": "入力のうちキャッシュに書いた分",
        "title": "Cache Creation Tokens",
        "type": "integer"
       },
       "cache_read_tokens": {
        "description": "入力のうちキャッシュから読んだ分",
        "title": "Cache Read Tokens",
        "type": "integer"
       },
       "cost_usd": {
        "description": "API に換算した額（ドル）",
        "title": "Cost Usd",
        "type": "number"
       },
       "count": {
        "description": "スパンの数",
        "title": "Count",
        "type": "integer"
       },
       "errors": {
        "description": "失敗・拒否で終わったスパンの数",
        "title": "Errors",
        "type": "integer"
       },
       "input_tokens": {
        "description": "入力トークン（キャッシュの分を含む）",
        "title": "Input Tokens",
        "type": "integer"
       },
       "output_tokens": {
        "title": "Output Tokens",
        "type": "integer"
       },
       "seconds": {
        "description": "かかった時間の合計（秒）",
        "title": "Seconds",
        "type": "number"
       }
      },
      "required": [
       "count",
       "seconds",
       "cost_usd",
       "errors",
       "input_tokens",
       "output_tokens",
       "cache_read_tokens",
       "cache_creation_tokens"
      ],
      "title": "UsageBucket",
      "type": "object"
     },
     "VersionChanges": {
      "additionalProperties": false,
      "description": "記録 1 件で変わったもの（ひとつ前の記録と比べて）。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "chapters": {
        "description": "本文が変わった章（設計書の並び順）",
        "items": {
         "$ref": "#/components/schemas/ChapterChange"
        },
        "title": "Chapters",
        "type": "array"
       },
       "other_files": {
        "description": "章の原稿のほかに変わったファイルの数",
        "minimum": 0.0,
        "title": "Other Files",
        "type": "integer"
       },
       "parent": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "比べた、ひとつ前の記録（初めの記録なら null）",
        "title": "Parent"
       }
      },
      "required": [
       "book_id",
       "book_version",
       "parent",
       "chapters",
       "other_files"
      ],
      "title": "VersionChanges",
      "type": "object"
     },
     "VersionChapter": {
      "additionalProperties": false,
      "description": "本のバージョンに並ぶ章 1 つ。",
      "properties": {
       "id": {
        "description": "章の ID（ch01 など）",
        "title": "Id",
        "type": "string"
       },
       "number": {
        "description": "表示する番号（設計書の並び順の通し番号）",
        "minimum": 1.0,
        "title": "Number",
        "type": "integer"
       },
       "title": {
        "description": "章の題",
        "title": "Title",
        "type": "string"
       },
       "written": {
        "description": "このバージョンに原稿があるか",
        "title": "Written",
        "type": "boolean"
       }
      },
      "required": [
       "id",
       "number",
       "title",
       "written"
      ],
      "title": "VersionChapter",
      "type": "object"
     },
     "VersionChapterText": {
      "additionalProperties": false,
      "description": "本の 1 つのバージョンの、章 1 つの本文。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "chapter_id": {
        "title": "Chapter Id",
        "type": "string"
       },
       "html": {
        "description": "章の原稿（HTML の断片）",
        "title": "Html",
        "type": "string"
       },
       "number": {
        "minimum": 1.0,
        "title": "Number",
        "type": "integer"
       },
       "schema_version": {
        "description": "約束 4 のバージョン",
        "title": "Schema Version",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "schema_version",
       "book_id",
       "book_version",
       "chapter_id",
       "number",
       "title",
       "html"
      ],
      "title": "VersionChapterText",
      "type": "object"
     },
     "VersionChapters": {
      "additionalProperties": false,
      "description": "本の 1 つのバージョンの章の並び（そのバージョンで最新の設計書から）。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "chapters": {
        "items": {
         "$ref": "#/components/schemas/VersionChapter"
        },
        "title": "Chapters",
        "type": "array"
       },
       "design_version": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "章の並びを取った設計書のバージョン。設計書がまだなければ空",
        "title": "Design Version"
       },
       "schema_version": {
        "description": "約束 4 のバージョン",
        "title": "Schema Version",
        "type": "string"
       }
      },
      "required": [
       "schema_version",
       "book_id",
       "book_version",
       "design_version",
       "chapters"
      ],
      "title": "VersionChapters",
      "type": "object"
     },
     "VersionEntry": {
      "additionalProperties": false,
      "description": "記録の 1 件（本のフォルダの git の 1 コミット）。",
      "properties": {
       "commit": {
        "description": "記録の commit",
        "title": "Commit",
        "type": "string"
       },
       "files_changed": {
        "description": "変わったファイルの数",
        "title": "Files Changed",
        "type": "integer"
       },
       "message": {
        "description": "何の区切りで記録したか",
        "title": "Message",
        "type": "string"
       },
       "recorded_at": {
        "description": "記録した時刻（ISO 8601）",
        "title": "Recorded At",
        "type": "string"
       },
       "short": {
        "description": "commit の頭 7 文字",
        "title": "Short",
        "type": "string"
       }
      },
      "required": [
       "commit",
       "short",
       "recorded_at",
       "message",
       "files_changed"
      ],
      "title": "VersionEntry",
      "type": "object"
     },
     "VersionPage": {
      "additionalProperties": false,
      "description": "記録の一覧の 1 ページ（新しい順）。",
      "properties": {
       "items": {
        "items": {
         "$ref": "#/components/schemas/VersionEntry"
        },
        "title": "Items",
        "type": "array"
       },
       "next_cursor": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "続きがあれば、次に cursor に渡す値",
        "title": "Next Cursor"
       }
      },
      "required": [
       "items",
       "next_cursor"
      ],
      "title": "VersionPage",
      "type": "object"
     },
     "VersionProgress": {
      "additionalProperties": false,
      "description": "本の 1 つのバージョンの進み具合（関門の判定の結果と仕上げ。#321）。",
      "properties": {
       "book_id": {
        "title": "Book Id",
        "type": "string"
       },
       "book_version": {
        "description": "本のバージョン（記録の commit）",
        "title": "Book Version",
        "type": "string"
       },
       "finished": {
        "description": "仕上げが済んでいるか",
        "title": "Finished",
        "type": "boolean"
       },
       "passed": {
        "description": "関門を通った章",
        "items": {
         "type": "string"
        },
        "title": "Passed",
        "type": "array"
       },
       "recorded": {
        "description": "このバージョンに進み具合の記録があるか",
        "title": "Recorded",
        "type": "boolean"
       },
       "schema_version": {
        "description": "約束 4 のバージョン",
        "title": "Schema Version",
        "type": "string"
       },
       "set_aside": {
        "description": "試行の上限まで通らず、脇に置いた章",
        "items": {
         "type": "string"
        },
        "title": "Set Aside",
        "type": "array"
       },
       "unwritten": {
        "description": "まだ書いていない章（素材待ちを含む）",
        "items": {
         "type": "string"
        },
        "title": "Unwritten",
        "type": "array"
       }
      },
      "required": [
       "schema_version",
       "book_id",
       "book_version",
       "recorded",
       "passed",
       "set_aside",
       "unwritten",
       "finished"
      ],
      "title": "VersionProgress",
      "type": "object"
     },
     "Wait": {
      "additionalProperties": false,
      "description": "本が待っているもの 1 つ。",
      "properties": {
       "kind": {
        "description": "利用枠（quota）・あなたの番（person）・素材（assets）",
        "enum": [
         "quota",
         "person",
         "assets"
        ],
        "title": "Kind",
        "type": "string"
       },
       "label": {
        "title": "Label",
        "type": "string"
       },
       "reason": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけ（利用枠だけ）",
        "title": "Reason"
       },
       "reason_code": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "待つわけの code（#466）",
        "title": "Reason Code"
       },
       "reason_values": {
        "additionalProperties": {
         "type": "string"
        },
        "description": "待つわけの値",
        "title": "Reason Values",
        "type": "object"
       },
       "until": {
        "anyOf": [
         {
          "type": "string"
         },
         {
          "type": "null"
         }
        ],
        "description": "戻る時刻（利用枠だけ）",
        "title": "Until"
       }
      },
      "required": [
       "kind",
       "label",
       "until",
       "reason",
       "reason_code",
       "reason_values"
      ],
      "title": "Wait",
      "type": "object"
     },
     "WritingProgress": {
      "additionalProperties": false,
      "description": "実行フェーズの進み具合。",
      "properties": {
       "chapters": {
        "items": {
         "$ref": "#/components/schemas/ChapterSummary"
        },
        "title": "Chapters",
        "type": "array"
       },
       "conflicts": {
        "description": "決めごとの食い違いの記録があるか",
        "title": "Conflicts",
        "type": "boolean"
       },
       "counts": {
        "$ref": "#/components/schemas/ChapterCounts"
       },
       "cover": {
        "$ref": "#/components/schemas/CoverSummary"
       },
       "design_version": {
        "title": "Design Version",
        "type": "string"
       },
       "site": {
        "description": "本のサイトを書き出したか",
        "title": "Site",
        "type": "boolean"
       },
       "waiting": {
        "description": "素材待ちの章の数",
        "title": "Waiting",
        "type": "integer"
       }
      },
      "required": [
       "design_version",
       "counts",
       "waiting",
       "chapters",
       "cover",
       "site",
       "conflicts"
      ],
      "title": "WritingProgress",
      "type": "object"
     },
     "YourTurnItem": {
      "additionalProperties": false,
      "description": "あなたの番 1 つ（人の答えを待っているもの。決め方は application/status.py）。",
      "properties": {
       "count": {
        "anyOf": [
         {
          "type": "integer"
         },
         {
          "type": "null"
         }
        ],
        "description": "件数（数えられないものは null）",
        "title": "Count"
       },
       "id": {
        "enum": [
         "questions",
         "requirements",
         "change",
         "revisions",
         "assets"
        ],
        "title": "Id",
        "type": "string"
       },
       "title": {
        "title": "Title",
        "type": "string"
       }
      },
      "required": [
       "id",
       "title",
       "count"
      ],
      "title": "YourTurnItem",
      "type": "object"
     }
    },
    "securitySchemes": {
     "bearer": {
      "description": "ID 提供元が出したアクセストークン（Tauri・CLI・MCP）",
      "scheme": "bearer",
      "type": "http"
     },
     "session": {
      "description": "画面のログインで受け取るクッキー（HttpOnly・SameSite=Strict）",
      "in": "cookie",
      "name": "evertome_session",
      "type": "apiKey"
     }
    }
   },
   "info": {
    "title": "Evertome",
    "version": "1.0.0"
   },
   "openapi": "3.1.0",
   "paths": {
    "/api/v1/agent-login": {
     "delete": {
      "operationId": "clear_agent_login",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/AgentLoginStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Clear Agent Login",
      "x-required-scope": "none"
     },
     "get": {
      "operationId": "get_agent_login",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/AgentLoginStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Agent Login",
      "x-required-scope": "none"
     },
     "put": {
      "description": "トークンを確かめて保存する。空白が入っている・API キーなら 400。",
      "operationId": "save_agent_login",
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/AgentLoginToken"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/AgentLoginStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Save Agent Login",
      "x-required-scope": "none"
     }
    },
    "/api/v1/agent-login:verify": {
     "post": {
      "description": "保存したトークンで、軽いモデルにごく短い問い合わせを 1 回して確かめる。\n\n利用枠を少し使う。トークンがまだなければ 409。",
      "operationId": "verify_agent_login",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/AgentLoginStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Verify Agent Login",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books": {
     "get": {
      "description": "本の一覧（新しく作った順）。",
      "operationId": "list_books",
      "parameters": [
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Books",
      "x-required-scope": "none"
     },
     "post": {
      "description": "新しい本。slug は公開用の名前（英語）で、控えのリポジトリ book-<slug> も作る（#100）。\n\n控えのリポジトリを作れなくても本は作り、backup_error に理由を入れて返す。",
      "operationId": "create_book",
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/BookCreate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "201": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/CreatedBook"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Create Book",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}": {
     "delete": {
      "description": "本のフォルダを、消さずに books/.trash/ に移す。動いている本は 409 で断る。",
      "operationId": "delete_book",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookTrashed"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Delete Book",
      "x-required-scope": "none"
     },
     "get": {
      "operationId": "book_detail",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookSummary"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Book Detail",
      "x-required-scope": "none"
     },
     "patch": {
      "description": "画面に出す名前を変える（#72）。ID（フォルダ名）・URL・サイトの題は変えない。",
      "operationId": "update_book",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/BookUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookSummary"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Update Book",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/backup": {
     "get": {
      "description": "控えの先と、送った状態。",
      "operationId": "get_backup",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BackupStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Backup",
      "x-required-scope": "none"
     },
     "put": {
      "description": "控えを送る先を決め、すぐに送る（空なら送るのをやめる）。\n\n送れなかった理由は last_error に出る。",
      "operationId": "set_backup",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/BackupUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BackupStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Set Backup",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/backup:create-repository": {
     "post": {
      "description": "book-<公開用の名前> の非公開リポジトリを GitHub に作り、控えの先にして送る（#100）。\n\nGitHub に問い合わせて送るので数十秒かかることがあり、仕事（202）にする（#269）。控えの先を\n書き換えるので、控えを読んだときの etag を If-Match に付ける（古ければ受け付けずに 412）。\n公開用の名前がまだなければ 400。リポジトリを作れなかった理由は仕事の error に出る。",
      "operationId": "create_backup_repository",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Create Backup Repository",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/backup:push": {
     "post": {
      "description": "まだ送っていない記録を控えに送る（202 と仕事。#269）。\n\n送れなかった理由は控えの状態の last_error と、仕事の summary に出る。",
      "operationId": "push_backup",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Push Backup",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/chapters": {
     "get": {
      "description": "章の一覧（設計書の並び順）。数（counts）は絞り込みによらず本の全部。",
      "operationId": "list_chapters",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "状態（waiting は素材待ち）",
        "in": "query",
        "name": "status",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "enum": [
            "passed",
            "needs_human",
            "todo",
            "waiting"
           ],
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "状態（waiting は素材待ち）",
         "title": "Status"
        }
       },
       {
        "description": "試行の数がこれ以上",
        "in": "query",
        "name": "min_attempts",
        "required": false,
        "schema": {
         "default": 0,
         "description": "試行の数がこれ以上",
         "maximum": 100,
         "minimum": 0,
         "title": "Min Attempts",
         "type": "integer"
        }
       },
       {
        "description": "ID・題・最後の結果に含む言葉",
        "in": "query",
        "name": "q",
        "required": false,
        "schema": {
         "default": "",
         "description": "ID・題・最後の結果に含む言葉",
         "maxLength": 200,
         "title": "Q",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChapterPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Chapters",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/chapters/{chapter_id}": {
     "get": {
      "description": "章 1 つ：今の様子・周ごとの判定・この章の修正項目。",
      "operationId": "get_chapter",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "chapter_id",
        "required": true,
        "schema": {
         "title": "Chapter Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChapterDetail"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Chapter",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/chat": {
     "get": {
      "description": "会話と、考えている途中か。",
      "operationId": "get_chat",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChatState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Chat",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/chat/messages": {
     "post": {
      "description": "発言（または聞き返しへの答え）を送り、エージェントのターンを仕事として裏で始める（202 と\nLocation。#269）。答えは GET /chat で読む。考えている途中なら 409。",
      "operationId": "send_chat_message",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/ChatMessageCreate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Send Chat Message",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/chat/proposals/{proposal_id}:accept": {
     "post": {
      "description": "修正項目の案を、採用の修正項目にする（やり直し・見送りの案は、今ある修正項目を変える）。\n\n案がなければ 404、もう押してあれば 409、案のとおりにできなければ 400。",
      "operationId": "accept_chat_proposal",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "proposal_id",
        "required": true,
        "schema": {
         "title": "Proposal Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChatState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Accept Chat Proposal",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/deployments": {
     "get": {
      "description": "本の公開の先ごとに今出ているものと、戻せるリリース、配布の記録（#319）。\n\n公開用の名前がまだなければ、どれも空。",
      "operationId": "get_deployments",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Deployments"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Deployments",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/documents": {
     "get": {
      "description": "計画の文書：設計書・決めきれなかったこと・計画レビュー（あるものだけ）。",
      "operationId": "documents",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "見出しと決まった文の言語（本の中身は本の言語のまま。#460）",
        "in": "query",
        "name": "lang",
        "required": false,
        "schema": {
         "default": "ja",
         "description": "見出しと決まった文の言語（本の中身は本の言語のまま。#460）",
         "enum": [
          "ja",
          "en"
         ],
         "title": "Lang",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/PlanDocuments"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Documents",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/evaluations": {
     "get": {
      "description": "残してある採点のうち、物差しごとにいちばん新しい 1 回と、LLM の採点の仕事の様子。",
      "operationId": "get_evaluations",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Evaluations"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Evaluations",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/evaluations/trend": {
     "get": {
      "description": "残してある採点を、採点の 1 回 × 物差しの項目ごとにまとめた点の推移（終えた順。#506）。\n\n記録をその場で DuckDB で読む（ADR 0092）。evaluator_version の違う回どうしは点を比べない。",
      "operationId": "get_score_trend",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ScoreTrend"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Score Trend",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/finish": {
     "get": {
      "description": "仕上げの状態と報告（まだ仕上げていなければ state は空、report は null）。",
      "operationId": "get_finish",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/FinishView"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Finish",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake": {
     "get": {
      "description": "要件定義の今の状態。ETag は下書きの印。",
      "operationId": "get_intake",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/IntakeState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Intake",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake/change:assess": {
     "post": {
      "description": "見積もりに失敗したとき、もう一度見積もる（仕事を返す）。",
      "operationId": "assess_again",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Assess Again",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake/change:decide": {
     "post": {
      "description": "人の選択。計画からやり直すなら、計画の新しい実行を始める。",
      "operationId": "decide",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/ChangeDecisionRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChangeDecided"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Decide",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake/draft": {
     "put": {
      "description": "人が下書きを直す。分野の要件書の形にない項目は捨てる。",
      "operationId": "edit_draft",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/RequirementsDocument"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/IntakeState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Edit Draft",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake/resources/{name}": {
     "delete": {
      "operationId": "remove_resource",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "資料の名前",
        "in": "path",
        "name": "name",
        "required": true,
        "schema": {
         "description": "資料の名前",
         "maxLength": 255,
         "pattern": "^[^/\\\\\\x00-\\x1f\\x7f]+$",
         "title": "Name",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/IntakeState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Remove Resource",
      "x-required-scope": "none"
     },
     "put": {
      "description": "資料を置く（#71）。中身はそのまま送る（multipart にしない）。同じ名前なら置き換える。",
      "operationId": "place_resource",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "資料の名前",
        "in": "path",
        "name": "name",
        "required": true,
        "schema": {
         "description": "資料の名前",
         "maxLength": 255,
         "pattern": "^[^/\\\\\\x00-\\x1f\\x7f]+$",
         "title": "Name",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/octet-stream": {
         "schema": {
          "format": "binary",
          "type": "string"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/IntakeState"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Place Resource",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake/turns": {
     "post": {
      "description": "人の番を送り、エージェントの次のターンを仕事として裏で始める（終わりは仕事で見る）。",
      "operationId": "answer",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/IntakeTurn"
         }
        }
       },
       "required": true
      },
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Answer",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/intake:commit": {
     "post": {
      "description": "読んだときの下書きを、要件書の新しいバージョンとして確定する。\n\n設計書がまだなければ、計画の新しい実行を始める（ここで制御がグラフに移る）。\n設計書があれば、計画には戻らず、影響の見積もりを裏で動かす。人が選ぶまで待つ（#62）。",
      "operationId": "commit",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/CommittedRequirements"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Commit",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger/entries": {
     "get": {
      "description": "決めごとの一覧（番号の順。却下も含む）。数（counts）は区切りによらず台帳の全部。",
      "operationId": "list_ledger_entries",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntryPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Ledger Entries",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger/entries/{entry_id}": {
     "get": {
      "operationId": "get_ledger_entry",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "entry_id",
        "required": true,
        "schema": {
         "title": "Entry Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntry"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Ledger Entry",
      "x-required-scope": "none"
     },
     "patch": {
      "description": "候補を承認する前に直す（広すぎる「使ってはいけない言い方」を削るなど）。決定は 400。",
      "operationId": "update_ledger_entry",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "entry_id",
        "required": true,
        "schema": {
         "title": "Entry Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/LedgerEntryUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntry"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Update Ledger Entry",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger/entries/{entry_id}:approve": {
     "post": {
      "description": "候補を決定にする。本文がその決めごとに反していれば、直す修正項目（採用）を足す。\n\n決定と矛盾すれば 400（replace なら、矛盾する決定を取り消して承認する）。",
      "operationId": "approve_ledger_entry",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "entry_id",
        "required": true,
        "schema": {
         "title": "Entry Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/LedgerApproval"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntryChange"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Approve Ledger Entry",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger/entries/{entry_id}:reject": {
     "post": {
      "description": "候補を却下する（同じ候補をまた足さないために残す）。",
      "operationId": "reject_ledger_entry",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "entry_id",
        "required": true,
        "schema": {
         "title": "Entry Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntry"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Reject Ledger Entry",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger/entries/{entry_id}:replace-value": {
     "post": {
      "description": "決定の値を差し替え、本文全体をそろえる修正項目（採用）を足す（#58）。候補は 400。",
      "operationId": "replace_ledger_value",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "entry_id",
        "required": true,
        "schema": {
         "title": "Entry Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/LedgerValueReplacement"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerEntryChange"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Replace Ledger Value",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger:approve-all": {
     "post": {
      "description": "残っている候補をまとめて承認する。決定と矛盾する候補は承認せずに残し、理由をメモする。",
      "operationId": "approve_all_ledger_entries",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LedgerBulkApproval"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Approve All Ledger Entries",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/ledger:triage": {
     "post": {
      "description": "候補を振り分け直す（多数派に合うものは承認し、重複・正反対は却下する）。\n\n候補が多いと時間がかかるので、仕事（202）にする（#269）。振り分けの報告は仕事の summary に出る。",
      "operationId": "triage_ledger",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Triage Ledger",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/links": {
     "get": {
      "description": "本 1 冊の、見に行ったリンク（URL か検索語ごと。新しく見に行った順）と、結果・役ごとの数。",
      "operationId": "get_book_links",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LinksView"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Book Links",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/loop": {
     "get": {
      "description": "動かしたいか・動いているか・見ているフェーズと次のフェーズ。",
      "operationId": "get_loop",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LoopStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Loop",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/loop:restart": {
     "post": {
      "description": "道具を更新したあと、動いているループを新しいコードで続きから動かす。",
      "operationId": "restart_loop",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LoopStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Restart Loop",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/loop:start": {
     "post": {
      "description": "ループを動かす。fresh なら最初から（続きからなら {} を送る）。",
      "operationId": "start_loop",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/LoopStart"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LoopStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Start Loop",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/loop:stop": {
     "post": {
      "operationId": "stop_loop",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LoopStatus"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Stop Loop",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/publish-conditions": {
     "get": {
      "description": "「公開」で上げるもの（テスト公開に今出ているもの）の条件（#321）。\n\nそのバージョンの進み具合（関門を通った章・脇に置いた章・まだの章・仕上げ）と、機械の採点の\nまとめ。見せるだけで、公開は止めない。テスト公開にまだ何も出ていなければ preview は空。",
      "operationId": "get_publish_conditions",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/PublishConditions"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Publish Conditions",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/requirements": {
     "get": {
      "description": "確定した要件書のバージョン（新しい順）。",
      "operationId": "list_requirements_versions",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RequirementsVersionPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Requirements Versions",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/requirements/{number}": {
     "get": {
      "operationId": "get_requirements_version",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "number",
        "required": true,
        "schema": {
         "minimum": 1,
         "title": "Number",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RequirementsVersionContent"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Requirements Version",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/revisions": {
     "get": {
      "description": "修正項目の一覧（古い順）。数（counts）と選べるページ（pages）は、区切りによらず本の全部。",
      "operationId": "list_revisions",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RevisionPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Revisions",
      "x-required-scope": "none"
     },
     "post": {
      "description": "画面で人が足す修正項目（はじめから採用）。知らないページ・選び方の誤りは 400。",
      "operationId": "add_revision",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/RevisionCreate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "201": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Revision"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Add Revision",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/revisions/{item_id}": {
     "get": {
      "operationId": "get_revision",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "item_id",
        "required": true,
        "schema": {
         "title": "Item Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Revision"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Revision",
      "x-required-scope": "none"
     },
     "patch": {
      "description": "送った項目だけを変える：ページ・場所・頼み方を書き直し、状態を移す（採用・見送り・候補に戻す。\n要確認から採用でやり直す）。全部を確かめてから 1 回で書く。\n\n移れない状態・書き直せない状態・知らないページは 400、印が古ければ 412。",
      "operationId": "update_revision",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "item_id",
        "required": true,
        "schema": {
         "title": "Item Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/RevisionUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Revision"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Update Revision",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/revisions:import-checks": {
     "post": {
      "description": "機械の検査（原稿と参考文献だけで確かめられるもの）の誤りを、採用の修正項目として足す。\n\n前に同じ項目を作っていれば作り直さない。全章の原稿と参考文献を読むので、仕事（202）にする\n（#269）。足した数は仕事の summary に出る。",
      "operationId": "import_check_revisions",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Import Check Revisions",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/runs": {
     "get": {
      "description": "実行の一覧（新しく始めた順）。",
      "operationId": "list_runs",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RunPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Runs",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/runs/{run_id}": {
     "get": {
      "description": "実行の概要：記録・グラフと役・今の位置・開いているスパン・フェーズの表。",
      "operationId": "run_detail",
      "parameters": [
       {
        "in": "path",
        "name": "run_id",
        "required": true,
        "schema": {
         "title": "Run Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RunDetail"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Run Detail",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/runs/{run_id}/metrics": {
     "get": {
      "description": "スパンから集計した数（時間・トークン・額・合格までの周の数など）。",
      "operationId": "run_metrics",
      "parameters": [
       {
        "in": "path",
        "name": "run_id",
        "required": true,
        "schema": {
         "title": "Run Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/RunMetrics"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Run Metrics",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/runs/{run_id}/sessions/{log_name}": {
     "get": {
      "description": "エージェントのセッションの生ログ（スパンの graphloop.session_log が指すファイル）。",
      "operationId": "session_log",
      "parameters": [
       {
        "in": "path",
        "name": "run_id",
        "required": true,
        "schema": {
         "title": "Run Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "log_name",
        "required": true,
        "schema": {
         "title": "Log Name",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "終わりから何行",
        "in": "query",
        "name": "tail",
        "required": false,
        "schema": {
         "default": 300,
         "description": "終わりから何行",
         "maximum": 5000,
         "minimum": 1,
         "title": "Tail",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/SessionLog"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Session Log",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/runs/{run_id}/spans": {
     "get": {
      "description": "スパン（記録した順）。続きは next_cursor から読む。\n\n増えたことは /events の run.spans_appended で届く。",
      "operationId": "run_spans",
      "parameters": [
       {
        "in": "path",
        "name": "run_id",
        "required": true,
        "schema": {
         "title": "Run Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor。なければ最初から",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 64,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor。なければ最初から",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページのスパンの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 1000,
         "description": "1 ページのスパンの数",
         "maximum": 5000,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/SpanPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Run Spans",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/settings": {
     "get": {
      "operationId": "get_book_settings",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookSettings"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Book Settings",
      "x-required-scope": "none"
     },
     "patch": {
      "description": "送った設定だけを変える（全部を確かめてから 1 回で書く）。\n\nコードの検証（verify_code。#68）は次の章の周から効く。取りに行ってよい場所（verify_domains。#91）、\n自動で直すか（auto_revise）、公開用の名前（publish_slug。#74。重なれば 409）。",
      "operationId": "update_book_settings",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/BookSettingsUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookSettings"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Update Book Settings",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/traces": {
     "get": {
      "description": "本 1 冊の仕事の単位（章の 1 試行・修正項目の 1 試行）。新しく始めた順。",
      "operationId": "list_traces",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       },
       {
        "description": "単位（chapter・revision）",
        "in": "query",
        "name": "unit",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "単位（chapter・revision）",
         "title": "Unit"
        }
       },
       {
        "description": "章の ID",
        "in": "query",
        "name": "chapter_id",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "章の ID",
         "title": "Chapter Id"
        }
       },
       {
        "description": "動いた役",
        "in": "query",
        "name": "role",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "動いた役",
         "title": "Role"
        }
       },
       {
        "description": "結果",
        "in": "query",
        "name": "result",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "enum": [
            "passed",
            "failed",
            "running",
            "stopped",
            "error"
           ],
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "結果",
         "title": "Result"
        }
       },
       {
        "description": "この日（始めた日）から",
        "in": "query",
        "name": "since",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "format": "date",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この日（始めた日）から",
         "title": "Since"
        }
       },
       {
        "description": "この日（始めた日）まで",
        "in": "query",
        "name": "until",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "format": "date",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この日（始めた日）まで",
         "title": "Until"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/TracePage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Traces",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/traces/{trace_id}": {
     "get": {
      "description": "仕事の単位 1 つ：要約・スパン・章の試行なら周ごとの判定。trace_id は一覧の id。",
      "operationId": "get_trace",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "trace_id",
        "required": true,
        "schema": {
         "title": "Trace Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/TraceDetail"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Trace",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions": {
     "get": {
      "description": "記録の一覧（新しい順）。",
      "operationId": "list_versions",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/VersionPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Versions",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions/{book_version}/changes": {
     "get": {
      "description": "記録 1 件で変わったもの（ひとつ前の記録と比べて本文が変わった章。#239）。",
      "operationId": "list_version_changes",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_version",
        "required": true,
        "schema": {
         "title": "Book Version",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/VersionChanges"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Version Changes",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions/{book_version}/chapters": {
     "get": {
      "description": "本のバージョンの章の並び（約束 4）。同じバージョンなら、いつ読んでも同じものが返る。",
      "operationId": "list_version_chapters",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_version",
        "required": true,
        "schema": {
         "title": "Book Version",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/VersionChapters"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Version Chapters",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}": {
     "get": {
      "description": "本のバージョンの章 1 つの本文（約束 4）。",
      "operationId": "get_version_chapter",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_version",
        "required": true,
        "schema": {
         "title": "Book Version",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "chapter_id",
        "required": true,
        "schema": {
         "title": "Chapter Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/VersionChapterText"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Version Chapter",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions/{book_version}/chapters/{chapter_id}/diff": {
     "get": {
      "description": "記録 1 件での章 1 つの本文の差分（段落・見出しなどのまとまりごと。#239）。",
      "operationId": "get_version_chapter_diff",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_version",
        "required": true,
        "schema": {
         "title": "Book Version",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "chapter_id",
        "required": true,
        "schema": {
         "title": "Chapter Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ChapterDiff"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Version Chapter Diff",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}/versions/{book_version}/progress": {
     "get": {
      "description": "本のバージョンの進み具合（約束 4。関門を通った章・脇に置いた章・仕上げ。#321）。",
      "operationId": "get_version_progress",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "in": "path",
        "name": "book_version",
        "required": true,
        "schema": {
         "title": "Book Version",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/VersionProgress"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Version Progress",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}:change-id": {
     "post": {
      "description": "本の ID（books/ の下のフォルダ名）を英語の名前に移す（#207）。\n\n題から作ったフォルダ名（例：LLM_入門）の本を移すためのもの。本ごとの git・控えのリポジトリ・\n公開用の名前は変えない（公開用の名前がない本は、新しい ID を公開用の名前にもする）。\n規則に合わなければ 400、ほかの本と重なる・動いている本は 409、読んだあとに直されていれば 412。",
      "operationId": "change_book_id",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/BookIdChangeRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookIdChange"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Change Book Id",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}:evaluate": {
     "post": {
      "description": "公開の先に今出ている本のバージョンを、機械の採点役で章ごとに採点する。\n\nその公開の先にまだ何も出ていなければ 400。",
      "operationId": "evaluate_book",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/EvaluateRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/PublishedEvaluation"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Evaluate Book",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}:evaluate-with-llm": {
     "post": {
      "description": "公開の先に今出ている本を、LLM の採点役で章ごとに採点する仕事を始める（202）。\n\n利用枠を使う（アプリのログイン。本番と同じサブスク）。結果は GET /evaluations で読む。\nその公開の先に何も出ていなければ 400、LLM の採点役がつながっていなければ 503、\n前の LLM の採点が動いていれば 409。",
      "operationId": "evaluate_book_with_llm",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/EvaluateRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Evaluate Book With Llm",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}:publish": {
     "post": {
      "description": "テスト公開（preview ブランチ）か公開（main ブランチ）を始める（202 と仕事）。\n\n押したときだけ出す。\n\nテスト公開は、本のバージョンからリリースを作って出す。ループが動いていても止めず、ループが\n最後に記録したバージョンから作る（#318）。公開は、テスト公開に今出ているリリースを作り直さずに\n上げる（#319）。設定・公開用の名前・書き出した本・テスト公開に出ているものがなければ、\n受け付けずに 400。公開・戻す・控えが動いていれば 409。git の失敗は仕事の error に出る。",
      "operationId": "publish_book",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/PublishRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Publish Book",
      "x-required-scope": "none"
     }
    },
    "/api/v1/books/{book_id}:rollback": {
     "post": {
      "description": "前にその公開の先に出したリリースを、作り直さずにもう一度出す（202 と仕事。#319・#269）。\n\nそのリリースを前に出したことがないか、置き場に残っていなければ、受け付けずに 400。",
      "operationId": "roll_back_book",
      "parameters": [
       {
        "in": "path",
        "name": "book_id",
        "required": true,
        "schema": {
         "title": "Book Id",
         "type": "string"
        }
       },
       {
        "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
        "in": "header",
        "name": "Idempotency-Key",
        "required": false,
        "schema": {
         "default": "",
         "description": "送り直しを見分ける鍵（同じ鍵なら、前に受け付けた仕事を返し、二度動かさない）",
         "pattern": "^(?:[A-Za-z0-9._:-]{8,200})?$",
         "title": "Idempotency-Key",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/RollbackRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Roll Back Book",
      "x-required-scope": "none"
     }
    },
    "/api/v1/events": {
     "get": {
      "description": "変化のイベント。受けた側は、知らせが来た資源を GET で読み直す。\n\nつなぐ前に JSON で last_event_id を受け取り、資源を読んでから、その番号を after にして\nSSE でつなぐと、読んだあとの変化を取りこぼさない。",
      "operationId": "list_events",
      "parameters": [
       {
        "description": "この本のイベントと、サーバー全体のイベントだけ",
        "in": "query",
        "name": "book_id",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この本のイベントと、サーバー全体のイベントだけ",
         "title": "Book Id"
        }
       },
       {
        "description": "この番号より後から。ないとき、JSON は今の番号だけを返し、SSE はこれから先を流す",
        "in": "query",
        "name": "after",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "pattern": "^[0-9]{1,20}$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この番号より後から。ないとき、JSON は今の番号だけを返し、SSE はこれから先を流す",
         "title": "After"
        }
       },
       {
        "description": "返す数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 100,
         "description": "返す数",
         "maximum": 1000,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       },
       {
        "description": "最後に受けたイベントの番号。続きから送る（覚えている範囲より前なら resync）",
        "in": "header",
        "name": "Last-Event-ID",
        "required": false,
        "schema": {
         "default": "",
         "description": "最後に受けたイベントの番号。続きから送る（覚えている範囲より前なら resync）",
         "pattern": "^(?:[0-9]{1,20})?$",
         "title": "Last-Event-Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/EventPage"
          }
         },
         "text/event-stream": {
          "schema": {
           "type": "string"
          }
         }
        },
        "description": "Accept: text/event-stream のとき、Server-Sent Events で流し続ける。1 件は `id: 番号`・`event: 種類`・`data: EventMessage の JSON`。覚えている範囲より前から続けようとしたときは `event: resync`（全部を読み直す）を先に送る。15 秒ごとに空の知らせ（`: keepalive`）を送る"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Events",
      "x-required-scope": "none"
     }
    },
    "/api/v1/experiment-models": {
     "get": {
      "description": "認証済みの候補、対応する役と既定の構成。",
      "operationId": "experiment_models",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ModelCatalog"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Experiment Models",
      "x-required-scope": "none"
     }
    },
    "/api/v1/experiments": {
     "post": {
      "description": "問題のセットから、組み合わせごとに copies 冊の実験の本を作り、要件書を確定する。\n\nstart なら計画のループを始める（利用枠を使う）。同じ実験の本がもうあれば、何も作らずに 409。\n問題のセットがなければ 404、書き換えられていれば 400。",
      "operationId": "start_experiment",
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/ExperimentRequest"
         }
        }
       },
       "required": true
      },
      "responses": {
       "201": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ExperimentStarted"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Start Experiment",
      "x-required-scope": "none"
     }
    },
    "/api/v1/experiments/{problem_set}/comparison": {
     "get": {
      "description": "問題のセットの実験の本を、1 冊ずつと、モデルの組み合わせごとに並べて比べる（#524）。\n\n進み具合（関門を通った章・1 回目で通った章・試行の数）、使った量（トークン・時間）、\n最新の実験の採点（項目ごとの平均）。読むだけで、本も利用枠も使わない。",
      "operationId": "compare_experiment",
      "parameters": [
       {
        "in": "path",
        "name": "problem_set",
        "required": true,
        "schema": {
         "title": "Problem Set",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ExperimentComparison"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Compare Experiment",
      "x-required-scope": "none"
     }
    },
    "/api/v1/experiments/{problem_set}:evaluate": {
     "post": {
      "description": "問題のセットの実験の本を、それぞれ最新の記録のバージョンで、機械の採点役で採点する（#536）。\n\n実験の本は公開しないので、公開の先は見ない。まだ記録がない本は skipped に入れる。",
      "operationId": "evaluate_experiment",
      "parameters": [
       {
        "in": "path",
        "name": "problem_set",
        "required": true,
        "schema": {
         "title": "Problem Set",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ExperimentEvaluation"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Evaluate Experiment",
      "x-required-scope": "none"
     }
    },
    "/api/v1/experiments/{problem_set}:evaluate-with-llm": {
     "post": {
      "description": "問題のセットの実験の本ごとに、LLM の採点の仕事を始める（202。利用枠を使う）。\n\n採点役は本番の表の Opus に固定し、書き手のモデルは見せない。結果は本ごとの\nGET /books/{id}/evaluations で読む。LLM の採点役がつながっていなければ 503。",
      "operationId": "evaluate_experiment_with_llm",
      "parameters": [
       {
        "in": "path",
        "name": "problem_set",
        "required": true,
        "schema": {
         "title": "Problem Set",
         "type": "string"
        }
       }
      ],
      "responses": {
       "202": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ExperimentLlmJobs"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Evaluate Experiment With Llm",
      "x-required-scope": "none"
     }
    },
    "/api/v1/health": {
     "get": {
      "description": "生きているか（鍵なしで読める）。",
      "operationId": "health",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/Health"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Health",
      "x-required-scope": "none"
     }
    },
    "/api/v1/jobs": {
     "get": {
      "description": "仕事（新しく受け付けた順）。",
      "operationId": "list_jobs",
      "parameters": [
       {
        "description": "この本の仕事だけ",
        "in": "query",
        "name": "book_id",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この本の仕事だけ",
         "title": "Book Id"
        }
       },
       {
        "description": "この状態の仕事だけ",
        "in": "query",
        "name": "state",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "enum": [
            "queued",
            "running",
            "succeeded",
            "failed",
            "canceled"
           ],
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この状態の仕事だけ",
         "title": "State"
        }
       },
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Jobs",
      "x-required-scope": "none"
     }
    },
    "/api/v1/jobs/{job_id}": {
     "get": {
      "operationId": "get_job",
      "parameters": [
       {
        "description": "仕事の ID",
        "in": "path",
        "name": "job_id",
        "required": true,
        "schema": {
         "description": "仕事の ID",
         "pattern": "^job-[0-9a-f]{16}-[0-9a-f]{8}$",
         "title": "Job Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Job",
      "x-required-scope": "none"
     }
    },
    "/api/v1/jobs/{job_id}:cancel": {
     "post": {
      "description": "仕事を取り消す。待っていればすぐ取り消し、動いていればワーカーに頼んで、止まるのを少し待つ\n（止まりきらなければ running のまま返し、終わりは仕事を読んで見る。#270）。終わった仕事は 409。",
      "operationId": "cancel_job",
      "parameters": [
       {
        "description": "仕事の ID",
        "in": "path",
        "name": "job_id",
        "required": true,
        "schema": {
         "description": "仕事の ID",
         "pattern": "^job-[0-9a-f]{16}-[0-9a-f]{8}$",
         "title": "Job Id",
         "type": "string"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/JobInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Cancel Job",
      "x-required-scope": "none"
     }
    },
    "/api/v1/links": {
     "get": {
      "description": "すべての本をまたいだ一覧。URL ごとに、使った本を並べる。",
      "operationId": "get_library_links",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/LinksView"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Library Links",
      "x-required-scope": "none"
     }
    },
    "/api/v1/problem-sets": {
     "get": {
      "description": "道具に同梱した問題のセット（モデルを比べるための決まった要件書）。",
      "operationId": "list_problem_sets",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemSetList"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Problem Sets",
      "x-required-scope": "none"
     }
    },
    "/api/v1/publish-settings": {
     "get": {
      "description": "公開用リポジトリの URL と、Cloudflare Pages のサイトの URL（全部の本で共通）。",
      "operationId": "get_publish_settings",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/PublishSettings"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Publish Settings",
      "x-required-scope": "none"
     },
     "put": {
      "description": "公開の設定を丸ごと置き換える。",
      "operationId": "save_publish_settings",
      "parameters": [
       {
        "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
        "in": "header",
        "name": "If-Match",
        "required": true,
        "schema": {
         "description": "読んだときの etag（必ず付ける）。今の印と合わなければ 412",
         "minLength": 1,
         "title": "If-Match",
         "type": "string"
        }
       }
      ],
      "requestBody": {
       "content": {
        "application/json": {
         "schema": {
          "$ref": "#/components/schemas/PublishSettingsUpdate"
         }
        }
       },
       "required": true
      },
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/PublishSettings"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Save Publish Settings",
      "x-required-scope": "none"
     }
    },
    "/api/v1/requirements": {
     "get": {
      "description": "確定した要件書がある本ごとの、いちばん新しいバージョン（作り物の本は除く）。",
      "operationId": "list_book_requirements",
      "parameters": [
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/BookRequirementsPage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Book Requirements",
      "x-required-scope": "none"
     }
    },
    "/api/v1/server": {
     "get": {
      "description": "サーバーの様子。code_outdated なら、画面の上に起こし直すよう知らせる。worker_running が\nfalse なら、仕事を動かすワーカーが動いていないことを知らせる（#270）。",
      "operationId": "server",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/ServerInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Server",
      "x-required-scope": "none"
     }
    },
    "/api/v1/session": {
     "delete": {
      "description": "画面のログアウト（セッションを消し、クッキーも消す）。",
      "operationId": "delete_session",
      "responses": {
       "204": {
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Delete Session",
      "x-required-scope": "none"
     },
     "get": {
      "description": "今の要求がだれか（画面は、これで admin の操作を出すかを決める）。",
      "operationId": "get_session",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/SessionInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Session",
      "x-required-scope": "none"
     }
    },
    "/api/v1/session:local": {
     "post": {
      "description": "この Mac の上の画面のログイン：提供元を通さずにクッキーを受け取る。外からは 403。",
      "operationId": "create_local_session",
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/SessionInfo"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Create Local Session",
      "x-required-scope": "none"
     }
    },
    "/api/v1/status": {
     "get": {
      "description": "全部の本の状態（新しく作った順）。あなたの番の数は全部の本で数える。",
      "operationId": "get_status",
      "parameters": [
       {
        "description": "待ちの種類で絞る（利用枠・あなたの番・素材）",
        "in": "query",
        "name": "wait",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "enum": [
            "quota",
            "person",
            "assets"
           ],
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "待ちの種類で絞る（利用枠・あなたの番・素材）",
         "title": "Wait"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/StatusBoard"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Status",
      "x-required-scope": "none"
     }
    },
    "/api/v1/traces": {
     "get": {
      "description": "全部の本の仕事の単位。新しく始めた順（#380）。",
      "operationId": "list_library_traces",
      "parameters": [
       {
        "description": "前のページの next_cursor",
        "in": "query",
        "name": "cursor",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 1024,
           "pattern": "^([0-9a-f]{2})*$",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "前のページの next_cursor",
         "title": "Cursor"
        }
       },
       {
        "description": "1 ページの数",
        "in": "query",
        "name": "limit",
        "required": false,
        "schema": {
         "default": 50,
         "description": "1 ページの数",
         "maximum": 200,
         "minimum": 1,
         "title": "Limit",
         "type": "integer"
        }
       },
       {
        "description": "単位（chapter・revision）",
        "in": "query",
        "name": "unit",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "単位（chapter・revision）",
         "title": "Unit"
        }
       },
       {
        "description": "章の ID",
        "in": "query",
        "name": "chapter_id",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "章の ID",
         "title": "Chapter Id"
        }
       },
       {
        "description": "動いた役",
        "in": "query",
        "name": "role",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "maxLength": 100,
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "動いた役",
         "title": "Role"
        }
       },
       {
        "description": "結果",
        "in": "query",
        "name": "result",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "enum": [
            "passed",
            "failed",
            "running",
            "stopped",
            "error"
           ],
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "結果",
         "title": "Result"
        }
       },
       {
        "description": "この日（始めた日）から",
        "in": "query",
        "name": "since",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "format": "date",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この日（始めた日）から",
         "title": "Since"
        }
       },
       {
        "description": "この日（始めた日）まで",
        "in": "query",
        "name": "until",
        "required": false,
        "schema": {
         "anyOf": [
          {
           "format": "date",
           "type": "string"
          },
          {
           "type": "null"
          }
         ],
         "description": "この日（始めた日）まで",
         "title": "Until"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/TracePage"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "List Library Traces",
      "x-required-scope": "none"
     }
    },
    "/api/v1/usage/daily": {
     "get": {
      "description": "日ごと・本ごとのエージェントの費用とトークン（実行と、チャットなどの仕事の両方）。\n\n期間は until から days 日ぶん（始まりと終わりの順が逆になる指定はできない形にしてある）。\n記録のファイル（spans.jsonl）をその場で DuckDB で読む（ADR 0092・0099）。",
      "operationId": "get_daily_usage",
      "parameters": [
       {
        "description": "終わりの日（含む。読む人の時差での日）",
        "in": "query",
        "name": "until",
        "required": true,
        "schema": {
         "description": "終わりの日（含む。読む人の時差での日）",
         "format": "date",
         "title": "Until",
         "type": "string"
        }
       },
       {
        "description": "until から遡る日の数（until を含む）",
        "in": "query",
        "name": "days",
        "required": false,
        "schema": {
         "default": 14,
         "description": "until から遡る日の数（until を含む）",
         "maximum": 366,
         "minimum": 1,
         "title": "Days",
         "type": "integer"
        }
       },
       {
        "description": "日を区切る時差（分）。日本は 540",
        "in": "query",
        "name": "utc_offset_minutes",
        "required": false,
        "schema": {
         "default": 0,
         "description": "日を区切る時差（分）。日本は 540",
         "maximum": 840,
         "minimum": -720,
         "title": "Utc Offset Minutes",
         "type": "integer"
        }
       }
      ],
      "responses": {
       "200": {
        "content": {
         "application/json": {
          "schema": {
           "$ref": "#/components/schemas/DailyUsageList"
          }
         }
        },
        "description": "Successful Response"
       },
       "4XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "要求の誤り（Problem Details）"
       },
       "5XX": {
        "content": {
         "application/problem+json": {
          "schema": {
           "$ref": "#/components/schemas/ProblemDetails"
          }
         }
        },
        "description": "サーバーの失敗（Problem Details）"
       }
      },
      "security": [],
      "summary": "Get Daily Usage",
      "x-required-scope": "none"
     }
    }
   }
  },
  "untyped": {}
 },
 "modules": [
  {
   "path": "evertome/__init__.py",
   "summary": "Evertome：要件定義から、計画・執筆・仕上げ・修正までをエージェントのループで回して、本のような長くて正確な文書を作り、直し続ける。"
  },
  {
   "path": "evertome/__main__.py",
   "summary": ""
  },
  {
   "path": "evertome/common/__init__.py",
   "summary": "どの層からも使う道具（標準ライブラリだけで書く）。"
  },
  {
   "path": "evertome/common/environment.py",
   "summary": "道具の環境変数を読む（ADR 0075・#445）。"
  },
  {
   "path": "evertome/common/etags.py",
   "summary": "資源の印（HTTP の ETag の形）と、読んだあとにほかで直されたときの誤り（#144・#145）。"
  },
  {
   "path": "evertome/common/file_lock.py",
   "summary": "ファイルのロック。本 1 冊の状態のファイル（domain/ports.py の StateLock の実装）と、"
  },
  {
   "path": "evertome/common/files.py",
   "summary": "ファイルの読み書きの共通処理。"
  },
  {
   "path": "evertome/common/text.py",
   "summary": "文字列の共通処理（標準ライブラリだけ）。"
  },
  {
   "path": "evertome/common/timing.py",
   "summary": "手順の段ごとにかかった秒数を測る（#312）。"
  },
  {
   "path": "evertome/contracts/__init__.py",
   "summary": "基盤どうしの約束の型（docs/architecture/solution-strategy.md の約束 1〜5）。"
  },
  {
   "path": "evertome/contracts/artifacts.py",
   "summary": "約束 4：成果物を読む口（本のバージョンを指定して、章を読む）。"
  },
  {
   "path": "evertome/contracts/delivery.py",
   "summary": "約束 5：公開できる本のバージョン（リリース）。"
  },
  {
   "path": "evertome/contracts/evaluation.py",
   "summary": "約束 3：評価の記録（docs/design/evaluation.md の「評価の記録の形」、ADR 0038）。"
  },
  {
   "path": "evertome/contracts/telemetry.py",
   "summary": "約束 2「記録の名前と形」（#502。docs/design/observability.md の約束 2、ADR 0091）。"
  },
  {
   "path": "evertome/delivery/__init__.py",
   "summary": "配布の基盤：公開できる本のバージョンを、公開の先へ出す（docs/design/delivery.md、ADR 0047）。"
  },
  {
   "path": "evertome/delivery/adapters/__init__.py",
   "summary": "配布が外とつながる実装（公開用リポジトリの git）。"
  },
  {
   "path": "evertome/delivery/adapters/reading_room.py",
   "summary": "テスト公開・公開・戻すの先を、配布用のサイト Reading Room にする（SitePublisher の実装）。"
  },
  {
   "path": "evertome/delivery/adapters/release_store.py",
   "summary": "成果物の置き場と配布の記録を、ファイルで持つ（delivery/domain/ports.py の ReleaseStore と"
  },
  {
   "path": "evertome/delivery/application/__init__.py",
   "summary": "配布の手順（置く・出す・公開の設定）。"
  },
  {
   "path": "evertome/delivery/application/deployments.py",
   "summary": "配布の手順：リリースを置く・出す・上げる・戻す、配布の記録を読む（#319。docs/design/delivery.md）。"
  },
  {
   "path": "evertome/delivery/application/publishing.py",
   "summary": "配布の手順：公開の設定と、本のサイトを公開の先へ出すこと（#74。docs/design/delivery.md）。"
  },
  {
   "path": "evertome/delivery/application/telemetry.py",
   "summary": "配布の流れを観測に出す（#320。docs/design/delivery.md の「観測へのつなぎ」）。"
  },
  {
   "path": "evertome/delivery/domain/__init__.py",
   "summary": "配布の規則と、外とつながる口（ports）。"
  },
  {
   "path": "evertome/delivery/domain/deployments.py",
   "summary": "配布の記録の規則：どの公開の先に、どの本の、どのリリースを出したか（#319。docs/design/delivery.md）。"
  },
  {
   "path": "evertome/delivery/domain/ports.py",
   "summary": "配布の基盤が外とつながる口（docs/design/delivery.md）。実装は delivery/adapters。"
  },
  {
   "path": "evertome/delivery/domain/publishing.py",
   "summary": "本のサイトの公開（#74）の規則：公開の先（テスト公開と公開）、設定、URL（配布の基盤。docs/design/delivery.md）。"
  },
  {
   "path": "evertome/entrypoints/__init__.py",
   "summary": "外からの入口（コマンド・常駐の設定）と、部品の組み立て。"
  },
  {
   "path": "evertome/entrypoints/api/__init__.py",
   "summary": "画面のサーバー：HTTP の API と画面の配信。処理は application のユースケースを呼ぶ。"
  },
  {
   "path": "evertome/entrypoints/api/app.py",
   "summary": "画面のサーバー：画面の配信と、ルーターの組み立て。"
  },
  {
   "path": "evertome/entrypoints/api/book_pages.py",
   "summary": "本のページと、掲載コードの実行環境を配るときの決まり（ADR 0123）。"
  },
  {
   "path": "evertome/entrypoints/api/deps.py",
   "summary": "ルーターが共通に使うもの：サーバー 1 つぶんの部品（ApiContext）と、FastAPI の依存関係。"
  },
  {
   "path": "evertome/entrypoints/api/headers.py",
   "summary": "操作が受け取るヘッダーの型。"
  },
  {
   "path": "evertome/entrypoints/api/jobs.py",
   "summary": "本ごとの仕事の「列」（要件定義・チャットなど）。ルーターはこれで仕事を受け付け、待っているか動いて"
  },
  {
   "path": "evertome/entrypoints/api/pagination.py",
   "summary": "一覧を ?cursor=&limit= で区切る（docs/design/api.md 2 節）。"
  },
  {
   "path": "evertome/entrypoints/api/problems.py",
   "summary": "失敗の返し方：すべての失敗を Problem Details（RFC 9457）の形にそろえる。"
  },
  {
   "path": "evertome/entrypoints/api/routers/__init__.py",
   "summary": "画面の API のルーター。"
  },
  {
   "path": "evertome/entrypoints/api/routers/books.py",
   "summary": "本：一覧・作る・見る・名前・ID・ゴミ箱、本の設定、進行（Start・Stop・Restart）、サーバーの様子、"
  },
  {
   "path": "evertome/entrypoints/api/routers/chapters.py",
   "summary": "章：一覧（状態・試行の数・言葉で絞り込み、サーバーで区切る）と章 1 つの詳細（#359）。読むだけ。"
  },
  {
   "path": "evertome/entrypoints/api/routers/chat.py",
   "summary": "右のチャット欄。型は schemas/chat.py（#147）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/evaluations.py",
   "summary": "評価（外からの採点）の操作（#343・#346。docs/design/evaluation.md の移り方 3）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/events.py",
   "summary": "変化のイベント（#150。docs/design/api.md 4 節）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/experiments.py",
   "summary": "問題のセットと、実験の本をまとめて作る操作（#523、ADR 0098）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/finish.py",
   "summary": "仕上げ：報告と、仕上げエージェントが直した差分を読む。型は schemas/finish.py（#146）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/intake.py",
   "summary": "要件定義：エージェントとの対話（裏で動かす）、下書きの書き換え、資料、確定、変更の見積もりと選択。"
  },
  {
   "path": "evertome/entrypoints/api/routers/jobs.py",
   "summary": "仕事（長い処理）を読む・取り消す（#149）。型は schemas/jobs.py。"
  },
  {
   "path": "evertome/entrypoints/api/routers/ledger.py",
   "summary": "決めごと台帳。型は schemas/ledger.py（#147）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/links.py",
   "summary": "見に行ったリンクの記録（#168）：本ごとの一覧と、本をまたいだ一覧。"
  },
  {
   "path": "evertome/entrypoints/api/routers/login.py",
   "summary": "アプリのログイン：エージェントが使う長期トークン（ターミナルの claude とは分ける）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/publish.py",
   "summary": "公開（#74）：公開の設定と、テスト公開・公開・戻す、配布の記録。"
  },
  {
   "path": "evertome/entrypoints/api/routers/revisions.py",
   "summary": "修正項目：一覧・1 つを見る、人が足す・直す（中身と状態）、機械の検査の取り込み。"
  },
  {
   "path": "evertome/entrypoints/api/routers/runs.py",
   "summary": "実行を読む API（読むだけ）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/session.py",
   "summary": "画面のログイン（#151・#283。ADR 0044）。型は schemas/session.py。"
  },
  {
   "path": "evertome/entrypoints/api/routers/status.py",
   "summary": "本をまたいだ状態（#379）：本ごとに、今どこで何を待っているか。控えと公開の状態も並べる（#101）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/traces.py",
   "summary": "トレース：仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧と単位 1 つ。"
  },
  {
   "path": "evertome/entrypoints/api/routers/usage.py",
   "summary": "本をまたいだ費用（#534）。読むだけ。観測の基盤の問い合わせ（DuckDB で記録をその場で読む）。"
  },
  {
   "path": "evertome/entrypoints/api/routers/versions.py",
   "summary": "本のバージョンの記録（#86）：記録の一覧と、控え（非公開の GitHub リポジトリ）の先・作る・送る。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/__init__.py",
   "summary": "API の送る中身と答えの型（OpenAPI の components になる）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/agent_login.py",
   "summary": "アプリのログイン（エージェントが使う長期トークン）の型（#148）。トークンの値は返さない。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/books.py",
   "summary": "本・本の設定・進行（ループ）・サーバーの様子の型（#144）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/chapters.py",
   "summary": "章の一覧と章 1 つの詳細の型（#359）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/chat.py",
   "summary": "右のチャット欄の型（#147）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/common.py",
   "summary": "資源をまたいで使う型。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/dialog.py",
   "summary": "エージェントとの対話の型（要件定義とチャット欄で共通。#145）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/evaluations.py",
   "summary": "評価（外からの採点）の型（#343）。記録の形は約束 3（contracts/evaluation.py）に合わせる。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/events.py",
   "summary": "変化のイベントの型（#150。docs/design/api.md 4 節）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/experiments.py",
   "summary": "問題のセットと実験の本の API の型（#523）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/finish.py",
   "summary": "仕上げの報告と、計画の文書（設計書・決めきれなかったこと・計画レビュー）の型（#146）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/intake.py",
   "summary": "要件定義（対話・下書き・資料・確定・変更の見積もり）と、確定した要件書の型（#145）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/jobs.py",
   "summary": "仕事（長い処理）の型（#149）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/ledger.py",
   "summary": "決めごと台帳の型（#147）。種類・状態の名前は domain/ledger.py の列挙と同じ。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/publishing.py",
   "summary": "公開の設定と、テスト公開・公開の型（#148）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/revisions.py",
   "summary": "修正項目の型（#147）。状態・出どころ・種類の名前は domain/revisions.py の列挙と同じ。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/runs.py",
   "summary": "実行（runs/ の 1 回分）の型：一覧・概要・スパン・集計・セッションの生ログ（#146）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/session.py",
   "summary": "画面のログインの型（#151）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/status.py",
   "summary": "本をまたいだ状態の型（#379）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/traces.py",
   "summary": "本 1 冊のトレースの型（#349）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/usage.py",
   "summary": "本をまたいだ費用の型（#534）。"
  },
  {
   "path": "evertome/entrypoints/api/schemas/versions.py",
   "summary": "本のバージョンの記録と、その控え（本ごとの非公開の GitHub リポジトリ）の型（#148）。"
  },
  {
   "path": "evertome/entrypoints/api/security.py",
   "summary": "だれの要求か（ID 提供元のアクセストークンか、画面のクッキー）と、その要求を受け付けてよいか"
  },
  {
   "path": "evertome/entrypoints/api/version.py",
   "summary": "API のバージョンと、入口の URL の前に付ける道（docs/design/api.md 2 節）。"
  },
  {
   "path": "evertome/entrypoints/bootstrap.py",
   "summary": "部品の組み立て。外部とつながる実装（adapters）を、内側の約束に差し込むのはここだけにする。"
  },
  {
   "path": "evertome/entrypoints/cli.py",
   "summary": "evertome コマンド。"
  },
  {
   "path": "evertome/entrypoints/contract_schemas.py",
   "summary": "基盤どうしの約束を、ほかのリポジトリが読める JSON Schema に書き出す（#415。ADR 0066）。"
  },
  {
   "path": "evertome/entrypoints/evaluating.py",
   "summary": "公開に出ている本を、あとから採点する流れを組む（#343。docs/design/evaluation.md の移り方 3）。"
  },
  {
   "path": "evertome/entrypoints/experiments.py",
   "summary": "問題のセットから、モデルの組み合わせごとに実験の本を作る手順（#523、ADR 0096・0098）。"
  },
  {
   "path": "evertome/entrypoints/ingest.py",
   "summary": "指定資料群に UTF-8 の原文を取り込む運用コマンド。"
  },
  {
   "path": "evertome/entrypoints/launchd.py",
   "summary": "macOS の launchd の設定（常駐させる plist を書き出す）。"
  },
  {
   "path": "evertome/entrypoints/model_catalog.py",
   "summary": "認証済みのモデル一覧のみを使用する。推論で利用可否を試さない。"
  },
  {
   "path": "evertome/entrypoints/observing.py",
   "summary": "観測の基盤を組み立てる（#503。ADR 0091）。"
  },
  {
   "path": "evertome/entrypoints/openapi_document.py",
   "summary": "API の約束（OpenAPI）の書き出し。"
  },
  {
   "path": "evertome/entrypoints/publishing.py",
   "summary": "テスト公開・公開・戻すの流れを組む（#74・#319）。"
  },
  {
   "path": "evertome/entrypoints/source_runtime.py",
   "summary": "本の取得ポリシーを、対話・各ノード・再開・再試行で適用する。"
  },
  {
   "path": "evertome/entrypoints/telemetry.py",
   "summary": "OpenTelemetry の SDK と送り先を組み立てる（#334。docs/design/observability.md の移り方 2）。"
  },
  {
   "path": "evertome/entrypoints/template_feedback.py",
   "summary": "ローカルの本を読み、教材の不足と機械検査の差を JSON で標準出力に書く。"
  },
  {
   "path": "evertome/entrypoints/verify_learning.py",
   "summary": "白紙からの検証と、停止中の検証本の再検査。配布や控えの登録はしない。"
  },
  {
   "path": "evertome/entrypoints/web_build.py",
   "summary": "配る画面を決め、ビルドした画面を Release から受け取って入れる（#495・#496、ADR 0090・0093）。"
  },
  {
   "path": "evertome/entrypoints/worker.py",
   "summary": "ワーカー（#270）：仕事の列から仕事を借りて、種類ごとの手順で動かす。"
  },
  {
   "path": "evertome/evaluation/__init__.py",
   "summary": "評価の基盤（evaluations）：道具が良くなったかを、ループの外から採点する（ADR 0038）。"
  },
  {
   "path": "evertome/evaluation/adapters/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/evaluation/adapters/artifacts.py",
   "summary": "採点するものを読む口を、約束 4（成果物を読む口）でつなぐ（#341）。"
  },
  {
   "path": "evertome/evaluation/adapters/duckdb_queries.py",
   "summary": "採点の記録（books/.evaluations/<本>.jsonl）を DuckDB でその場で読む（#506。ADR 0092）。"
  },
  {
   "path": "evertome/evaluation/adapters/problem_sets.py",
   "summary": "道具に同梱した問題のセット（evaluation/problem_sets/<id>/v<番号>.json）を読む（#523）。"
  },
  {
   "path": "evertome/evaluation/adapters/run_store.py",
   "summary": "採点の記録のファイル（#346）：books/.evaluations/<本の ID>.jsonl に 1 回 1 行で足していく。"
  },
  {
   "path": "evertome/evaluation/adapters/telemetry.py",
   "summary": "採点の結果を、OpenTelemetry の出来事（約束 3）として出す。"
  },
  {
   "path": "evertome/evaluation/application/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/evaluation/application/grading.py",
   "summary": "章を採点する手順：物差しの項目ごとに採点役を呼び、外からの採点の記録にして出す。"
  },
  {
   "path": "evertome/evaluation/domain/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/evaluation/domain/llm.py",
   "summary": "LLM の採点役と、その物差し（#346。docs/design/evaluation.md の移り方 3）。"
  },
  {
   "path": "evertome/evaluation/domain/machine.py",
   "summary": "機械の採点役と、最初の物差し（#343。docs/design/evaluation.md の移り方 3）。"
  },
  {
   "path": "evertome/evaluation/domain/ports.py",
   "summary": "評価の基盤が外と話す口（docs/design/evaluation.md）。"
  },
  {
   "path": "evertome/evaluation/domain/problem_sets.py",
   "summary": "問題のセット：モデルや設定を比べるための、決まった要件書（docs/design/evaluation.md、#523）。"
  },
  {
   "path": "evertome/evaluation/domain/rubric.py",
   "summary": "物差し：何を良しとするか（docs/design/evaluation.md の「中の部品」）。"
  },
  {
   "path": "evertome/evaluation/domain/runs.py",
   "summary": "採点の 1 回（#346）：どの本のどのバージョンを、どの物差しと採点役で採点し、どうだったか。"
  },
  {
   "path": "evertome/generation/__init__.py",
   "summary": "生成の基盤：要件書から本を作るループ（計画・執筆・仕上げ・修正）。ADR 0091。"
  },
  {
   "path": "evertome/generation/adapters/__init__.py",
   "summary": "外部とのつながり（Claude Agent SDK・通知・作り物のセッション）。内側の約束を実装する。"
  },
  {
   "path": "evertome/generation/adapters/app_data.py",
   "summary": "アプリのデータの置き場所（エージェントのログイン・ID 提供元の設定など、本の外に置くもの）。"
  },
  {
   "path": "evertome/generation/adapters/auth/__init__.py",
   "summary": "外の ID 提供元とのつながり（ADR 0044）。"
  },
  {
   "path": "evertome/generation/adapters/auth/browser_login.py",
   "summary": "外から開いた画面のログイン：認可コード＋PKCE をサーバーが行う（BFF。#283、ADR 0044）。"
  },
  {
   "path": "evertome/generation/adapters/auth/oidc.py",
   "summary": "提供元（OpenID Connect）が出したアクセストークン（JWT）を確かめる（#151。ADR 0044）。"
  },
  {
   "path": "evertome/generation/adapters/claude/__init__.py",
   "summary": "エージェントの実行：Agent SDK のセッション、フック、スキルの検査。"
  },
  {
   "path": "evertome/generation/adapters/claude/dialog.py",
   "summary": "対話の 1 ターン（要件定義とチャット欄）を Claude Agent SDK で動かす。"
  },
  {
   "path": "evertome/generation/adapters/claude/executor.py",
   "summary": "エージェントのノードを 1 回動かす（実行器から呼ばれる）。"
  },
  {
   "path": "evertome/generation/adapters/claude/hooks.py",
   "summary": "道具を使う前後のフック：役の取り決めを守らせ、道具のスパンを作る。"
  },
  {
   "path": "evertome/generation/adapters/claude/login.py",
   "summary": "エージェントが使う、アプリ専用のログイン（domain/ports.py の AgentLogin の実装）。"
  },
  {
   "path": "evertome/generation/adapters/claude/options.py",
   "summary": "役の定義から、Agent SDK の ClaudeAgentOptions を作る。"
  },
  {
   "path": "evertome/generation/adapters/claude/restricted.py",
   "summary": "モデルには構造化応答だけを許す。作業ツリーも前回のログも渡さない。"
  },
  {
   "path": "evertome/generation/adapters/claude/session.py",
   "summary": "Claude Agent SDK でエージェントを 1 回動かし、結果を型付きで返す。"
  },
  {
   "path": "evertome/generation/adapters/claude/skills.py",
   "summary": "スキルの取りこぼしの検査（起動の前・開始時・終了後の 3 回）。"
  },
  {
   "path": "evertome/generation/adapters/claude/usage.py",
   "summary": "Anthropic の usage を、記録の名前（約束 2）の属性にする。"
  },
  {
   "path": "evertome/generation/adapters/codex/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/adapters/codex/executor.py",
   "summary": "Codex は全役で read-only。検証した章の原稿だけをアプリが保存する。"
  },
  {
   "path": "evertome/generation/adapters/codex/session.py",
   "summary": "専用の ChatGPT ログインを使い、公式 SDK の有効期間を排他する。"
  },
  {
   "path": "evertome/generation/adapters/documents/__init__.py",
   "summary": "人が渡した文書を、エージェントが読める形にする（PDF の文字起こし）。"
  },
  {
   "path": "evertome/generation/adapters/documents/pdf_text.py",
   "summary": "PDF から、ページごとの文字を取り出す（pypdf。#71）。"
  },
  {
   "path": "evertome/generation/adapters/fake/__init__.py",
   "summary": "テストと作り物で動かすときの、偽物の実装。"
  },
  {
   "path": "evertome/generation/adapters/fake/backup.py",
   "summary": "控えのリポジトリを、手元のフォルダの bare リポジトリで用意する偽物（GitHub の代わり。#100）。"
  },
  {
   "path": "evertome/generation/adapters/fake/rendering.py",
   "summary": "作り物の書き出し：CSS と図の PNG を作ったことにする（利用枠も Chromium も使わない）。"
  },
  {
   "path": "evertome/generation/adapters/fake/session.py",
   "summary": "利用枠を使わずにグラフを通しで動かすための、作り物のセッション。"
  },
  {
   "path": "evertome/generation/adapters/notify/__init__.py",
   "summary": "通知の実装（macOS の通知センター）と、ふだん使う通知の組み立て。"
  },
  {
   "path": "evertome/generation/adapters/process/__init__.py",
   "summary": "ループのプロセスを起こす口（domain/ports.py の LoopLauncher）。"
  },
  {
   "path": "evertome/generation/adapters/process/launcher.py",
   "summary": "ループのプロセスを起こし、生きているかを見る（domain/ports.py の LoopLauncher）。"
  },
  {
   "path": "evertome/generation/adapters/rendering/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/adapters/rendering/browser.py",
   "summary": "ページの CSS と図の PNG を作る（決まった手順なので、プログラムで行う）。"
  },
  {
   "path": "evertome/generation/adapters/rendering/lab.py",
   "summary": "検査用 Chromium。外のページは開かず、組み立てと同じ Worker だけを実行する。"
  },
  {
   "path": "evertome/generation/adapters/rendering/lab_runtime.py",
   "summary": "掲載コードの実行環境（Pyodide・QuickJS）のファイル。検査と画面のサーバーが同じものを使う。"
  },
  {
   "path": "evertome/generation/adapters/rendering/learning.py",
   "summary": "生成済みページを外部通信なしで操作し、画面の表示を宣言から独立に再計算する。"
  },
  {
   "path": "evertome/generation/adapters/rendering/lesson_host.py",
   "summary": "掲載コード 1 つを、決めた名前だけを渡して動かす台。選んだバージョンの Python が直接動かす。"
  },
  {
   "path": "evertome/generation/adapters/rendering/python_versions.py",
   "summary": "要件書のバージョンの Python を探し、掲載コードをそのバージョンで動かす（ADR 0131）。"
  },
  {
   "path": "evertome/generation/adapters/rendering/screenshot.py",
   "summary": "図の HTML を PNG にする（render.py が別のプロセスとして呼ぶ）。"
  },
  {
   "path": "evertome/generation/adapters/rendering/stages.py",
   "summary": "組み上がったページの動く図を、読者と同じように動かして確かめる。"
  },
  {
   "path": "evertome/generation/adapters/rendering/video.py",
   "summary": "動画を選んだ本だけが生成時に FFmpeg を使う。入力はローカルのバイト列に限定。"
  },
  {
   "path": "evertome/generation/adapters/source_access.py",
   "summary": "運用環境の権限を読み直す。接続情報・主体は book.json から受け取らない。"
  },
  {
   "path": "evertome/generation/adapters/source_mcp.py",
   "summary": "Streamable HTTP の JSON 応答を使う読み取り専用クライアント。"
  },
  {
   "path": "evertome/generation/adapters/source_rag.py",
   "summary": "運用者が投入する版付きの原文と転置索引。閲覧主体はサーバー側で固定する。"
  },
  {
   "path": "evertome/generation/adapters/source_web.py",
   "summary": "検索語を外部に送らず、指定ページと一段下のリンクを読む。"
  },
  {
   "path": "evertome/generation/adapters/storage/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/adapters/storage/audit.py",
   "summary": "書き換える操作の記録の置き場（books/.server/audit.jsonl。#151）。1 行 1 件の追記。"
  },
  {
   "path": "evertome/generation/adapters/storage/book_files.py",
   "summary": "本のフォルダの中のファイルを探す（ファイルの一覧と、図の更新時刻）。"
  },
  {
   "path": "evertome/generation/adapters/storage/book_meta.py",
   "summary": "本の設定のファイル（<本>/book.json）の読み書き（ports の BookMetaRepository。#306）。"
  },
  {
   "path": "evertome/generation/adapters/storage/changes.py",
   "summary": "本のフォルダの変化を見分ける印を集める（#150。約束は domain/ports.py の ChangeProbe）。"
  },
  {
   "path": "evertome/generation/adapters/storage/config_versions.py",
   "summary": "設定のバージョンの元の JSON を、本の置き場の隣に残す（books/.config-versions/<指紋>.json）。"
  },
  {
   "path": "evertome/generation/adapters/storage/conversations.py",
   "summary": "対話の置き場。要件定義（<本>/requirements/）と、右のチャット欄（<本>/chat/）で使う。"
  },
  {
   "path": "evertome/generation/adapters/storage/finish.py",
   "summary": "仕上げの人の確認の状態（finish/state.json）と報告（finish/report.json）の読み書き。"
  },
  {
   "path": "evertome/generation/adapters/storage/job_queue.py",
   "summary": "仕事の列の置き場（domain/ports.py の JobQueue。#270）：books/.server/queue/ のファイル。"
  },
  {
   "path": "evertome/generation/adapters/storage/jobs.py",
   "summary": "仕事の記録の置き場（books/<本>/jobs/<ID>.json。#149）。"
  },
  {
   "path": "evertome/generation/adapters/storage/ledger.py",
   "summary": "決めごと台帳の読み書き（write/ledger.json と、矛盾を残す write/conflicts.md）。"
  },
  {
   "path": "evertome/generation/adapters/storage/library.py",
   "summary": "本の一覧（books/ の下の、book.json があるフォルダ 1 つが 1 冊）。domain/ports.py の BookCatalog。"
  },
  {
   "path": "evertome/generation/adapters/storage/link_visits.py",
   "summary": "見に行ったリンクの記録の読み書き（research/。#168）。"
  },
  {
   "path": "evertome/generation/adapters/storage/plan.py",
   "summary": "計画フェーズのファイルの読み書き。"
  },
  {
   "path": "evertome/generation/adapters/storage/progress.py",
   "summary": "実行フェーズのファイルの読み書き。"
  },
  {
   "path": "evertome/generation/adapters/storage/resources.py",
   "summary": "要件定義の資料の置き場（#71）。"
  },
  {
   "path": "evertome/generation/adapters/storage/revisions.py",
   "summary": "修正項目の読み書き（revise/items.json）。"
  },
  {
   "path": "evertome/generation/adapters/storage/source_snapshot.py",
   "summary": "再開時も最初の許可を上限にする。"
  },
  {
   "path": "evertome/generation/adapters/versioning/__init__.py",
   "summary": "本のバージョンの記録（#86）。"
  },
  {
   "path": "evertome/generation/adapters/versioning/git_versioning.py",
   "summary": "本のバージョンを、本のフォルダの git で記録する（domain/ports.py の BookVersioning。#86）。"
  },
  {
   "path": "evertome/generation/adapters/versioning/github_repositories.py",
   "summary": "本の控えを送る非公開の GitHub リポジトリを gh で作る（ports の BackupRepositories。#100）。"
  },
  {
   "path": "evertome/generation/application/__init__.py",
   "summary": "ユースケース（何をどの順でやるか）。"
  },
  {
   "path": "evertome/generation/application/agents.py",
   "summary": "役に共通の設定と部品：持たせる道具、試行と周の上限、執筆が動かす機械の検査のコマンド、"
  },
  {
   "path": "evertome/generation/application/app.py",
   "summary": "本 1 冊ぶんの、ループの組み立て（エンジンに渡す DomainApp）。"
  },
  {
   "path": "evertome/generation/application/artifacts.py",
   "summary": "約束 4（成果物を読む口）の生成の側：本のバージョンを指定して、章の並びと本文を読む（#341）。"
  },
  {
   "path": "evertome/generation/application/assets.py",
   "summary": "本の素材（books/<本>/assets/）。図で使うもの（AWS の公式アイコンなど）を人が置く。"
  },
  {
   "path": "evertome/generation/application/book_ids.py",
   "summary": "本の ID（books/ の下のフォルダ名）を英語の識別子に移す（#207）。"
  },
  {
   "path": "evertome/generation/application/book_settings.py",
   "summary": "本の名前と本ごとの設定（book.json）を、同時に直したときに上書きしない形で読み書きする（#144）。"
  },
  {
   "path": "evertome/generation/application/books.py",
   "summary": "本 1 冊について画面が使うもの：一覧に出すまとめ、要件定義の対話、成果物（設計書を人が読む"
  },
  {
   "path": "evertome/generation/application/change_log.py",
   "summary": "本の変更の記録（#239、ADR 0063）：記録 1 件で、どの章の本文がどれだけ変わったかと、その差分。"
  },
  {
   "path": "evertome/generation/application/chapter_code.py",
   "summary": "章のコードのファイルの一覧（付録に載せる一覧と、コードの検証役に渡す一覧で同じ決まりを使う。#308）。"
  },
  {
   "path": "evertome/generation/application/chapters.py",
   "summary": "章の一覧と、章 1 つの詳細（#359）。章を本の言葉で探して開くため。"
  },
  {
   "path": "evertome/generation/application/chat/__init__.py",
   "summary": "画面の右のチャット欄（docs/design/chat.md）。"
  },
  {
   "path": "evertome/generation/application/chat/context.py",
   "summary": "チャットのエージェントに、答えるたびに渡すもの：本の今の状態と、使い方（マニュアル）の場所。"
  },
  {
   "path": "evertome/generation/application/chat/model.py",
   "summary": "チャット欄の 1 ターンの形（構造化した出力）。"
  },
  {
   "path": "evertome/generation/application/chat/prompts.py",
   "summary": "チャットのエージェントへの指示。"
  },
  {
   "path": "evertome/generation/application/chat/simulated.py",
   "summary": "作り物で動かす本のチャット（エージェントを呼ばずに、画面と流れだけを試す）。"
  },
  {
   "path": "evertome/generation/application/chat/turn.py",
   "summary": "チャット欄の 1 ターンを動かし、修正項目の案を修正項目にする。"
  },
  {
   "path": "evertome/generation/application/checks.py",
   "summary": "章の機械の検査（関門の一部）。check_chapter.py（教科書のループ）を移したもの。"
  },
  {
   "path": "evertome/generation/application/config_version.py",
   "summary": "今のコードと本の設定から、設定のバージョンを作る（約束 1。#512、ADR 0097）。"
  },
  {
   "path": "evertome/generation/application/dialog.py",
   "summary": "対話の質問の形（要件定義とチャット欄で共通）。"
  },
  {
   "path": "evertome/generation/application/etags.py",
   "summary": "修正項目と台帳の決めごとの印（#147）。印の作り方と StaleError は common/etags.py。"
  },
  {
   "path": "evertome/generation/application/events.py",
   "summary": "変化をイベントとして全部の入口に届ける（#150。docs/design/api.md 4 節）。"
  },
  {
   "path": "evertome/generation/application/feedback.py",
   "summary": "章の再試行で件数を増やさず、表現の不足と個別の指摘を集計する。"
  },
  {
   "path": "evertome/generation/application/jobs.py",
   "summary": "仕事を受け付けて列に積み（JobBoard）、ワーカーが取り出して動かす（Worker）。記録は本のフォルダ。"
  },
  {
   "path": "evertome/generation/application/ledger.py",
   "summary": "台帳の候補の自動の振り分け（docs/design/decision-ledger.md）。"
  },
  {
   "path": "evertome/generation/application/link_visits.py",
   "summary": "見に行ったリンクの記録（#168）の手順：生ログから記録を足す、画面に出す一覧を作る。"
  },
  {
   "path": "evertome/generation/application/loops.py",
   "summary": "ループ 1 つぶんの組み立て（DomainApp）と、動かすための関数。"
  },
  {
   "path": "evertome/generation/application/new_book.py",
   "summary": "新しい本を作る手順（#100）：本のフォルダを作り、公開用の名前を決め、控えのリポジトリを用意する。"
  },
  {
   "path": "evertome/generation/application/partial_update.py",
   "summary": "要件の変更で「一部を直す」：設計書の該当部分と章だけを直す（#64、#47 の D2）。"
  },
  {
   "path": "evertome/generation/application/phases/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/application/phases/finish/__init__.py",
   "summary": "仕上げフェーズ：書き上げた本を 1 冊として通して見て、章をまたぐ揃いを整える。"
  },
  {
   "path": "evertome/generation/application/phases/finish/graphs.py",
   "summary": "仕上げのグラフ（ループは置かない。docs/design/overview.md）。"
  },
  {
   "path": "evertome/generation/application/phases/finish/nodes.py",
   "summary": "仕上げのグラフの関数のノード（決まった手順なので、プログラムで行う）。"
  },
  {
   "path": "evertome/generation/application/phases/finish/prompts.py",
   "summary": "仕上げフェーズの役に渡す指示。"
  },
  {
   "path": "evertome/generation/application/phases/finish/roles.py",
   "summary": "仕上げの役：一貫性レビュー（部ごと・全体）、図のレビュー、仕上げエージェント。"
  },
  {
   "path": "evertome/generation/application/phases/finish/schemas.py",
   "summary": "仕上げフェーズの役が返す形（構造化した出力）。"
  },
  {
   "path": "evertome/generation/application/phases/finish/simulated.py",
   "summary": "--simulate のときの仕上げの役の出力（利用枠を使わずにグラフを通す）。"
  },
  {
   "path": "evertome/generation/application/phases/plan/__init__.py",
   "summary": "計画フェーズ：要件書から、本の構成と章ごとのタスク（設計書）を作る。"
  },
  {
   "path": "evertome/generation/application/phases/plan/graphs.py",
   "summary": "計画のグラフ。"
  },
  {
   "path": "evertome/generation/application/phases/plan/nodes.py",
   "summary": "計画フェーズの関数ノード（決まった手順。エージェントは使わない）。"
  },
  {
   "path": "evertome/generation/application/phases/plan/prompts.py",
   "summary": "計画エージェントと計画レビューへの指示。"
  },
  {
   "path": "evertome/generation/application/phases/plan/repair.py",
   "summary": "査読から戻った計画案は実行のチェックポイントにだけ保存し、承認後に版を作る。"
  },
  {
   "path": "evertome/generation/application/phases/plan/roles.py",
   "summary": "計画フェーズの役：計画エージェント（構成・細分化）と計画レビュー。"
  },
  {
   "path": "evertome/generation/application/phases/plan/schemas.py",
   "summary": "計画フェーズの役が返す形のうち、設計書そのものではないもの（計画レビューの判定）。"
  },
  {
   "path": "evertome/generation/application/phases/plan/simulated.py",
   "summary": "--simulate のときの計画の役の出力（利用枠を使わずにグラフを通す）。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/__init__.py",
   "summary": "要件定義（フェーズ 1）：グラフの外で、人と対話して要件書を作る。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/model.py",
   "summary": "要件定義の対話の形。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/prompts.py",
   "summary": "要件定義エージェントと調査エージェントへの指示。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/simulated.py",
   "summary": "要件定義の作り物のセッション（画面を試すときだけ。利用枠を使わない）。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/spec.py",
   "summary": "要件書の形（JSON Schema）と、決まった手順の検査。"
  },
  {
   "path": "evertome/generation/application/phases/requirements/turn.py",
   "summary": "要件定義の 1 ターンを動かす。"
  },
  {
   "path": "evertome/generation/application/phases/revise/__init__.py",
   "summary": "修正フェーズ：できあがった本を、人の指摘・読者のフィードバック・機械の検査で直し続ける。"
  },
  {
   "path": "evertome/generation/application/phases/revise/graphs.py",
   "summary": "修正フェーズのグラフ。"
  },
  {
   "path": "evertome/generation/application/phases/revise/nodes.py",
   "summary": "直すループの関数のノード（決まった手順なので、プログラムで行う）。"
  },
  {
   "path": "evertome/generation/application/phases/revise/prompts.py",
   "summary": "直すループの役に渡す指示。"
  },
  {
   "path": "evertome/generation/application/phases/revise/roles.py",
   "summary": "直すループの役：振り分け役、直す役、内容の検査役、出典の検査役。"
  },
  {
   "path": "evertome/generation/application/phases/revise/schemas.py",
   "summary": "直すループの役が返す形（構造化した出力）。"
  },
  {
   "path": "evertome/generation/application/phases/revise/simulated.py",
   "summary": "--simulate のときの直すループの役の出力（利用枠を使わずにグラフを通す）。"
  },
  {
   "path": "evertome/generation/application/phases/write/__init__.py",
   "summary": "実行フェーズ：設計書の章を、執筆 → 内容精査 → 出典確認 → 関門のループで書き上げる。"
  },
  {
   "path": "evertome/generation/application/phases/write/gate_records.py",
   "summary": "章の関門の判定を、評価の記録（約束 3。contracts/evaluation.py）としても出す（#337）。"
  },
  {
   "path": "evertome/generation/application/phases/write/graphs.py",
   "summary": "実行フェーズのグラフ。"
  },
  {
   "path": "evertome/generation/application/phases/write/nodes.py",
   "summary": "実行フェーズの関数ノード（決まった手順。エージェントは使わない）。"
  },
  {
   "path": "evertome/generation/application/phases/write/prompts.py",
   "summary": "実行フェーズの役に渡す指示。"
  },
  {
   "path": "evertome/generation/application/phases/write/roles.py",
   "summary": "実行フェーズの役：執筆、内容の検査、出典の検査、コードの検証。"
  },
  {
   "path": "evertome/generation/application/phases/write/simulated.py",
   "summary": "--simulate のときの実行フェーズの役の出力（利用枠を使わずにグラフを通す）。"
  },
  {
   "path": "evertome/generation/application/prompts.py",
   "summary": "役への指示の、フェーズをまたいで使う部品（書き方の決まり、指摘の区分、本の前提）。"
  },
  {
   "path": "evertome/generation/application/publishing.py",
   "summary": "公開のうち生成が受け持つところ（#74。docs/design/delivery.md）。"
  },
  {
   "path": "evertome/generation/application/records.py",
   "summary": "台帳・修正項目・仕上げの状態の操作。domain の規則と、保存の約束（domain/ports.py）をつなぐ。"
  },
  {
   "path": "evertome/generation/application/reports.py",
   "summary": "役が返す判定と報告の形（構造化した出力）。実行・仕上げ・修正のフェーズで共通に使う。"
  },
  {
   "path": "evertome/generation/application/requirements_change.py",
   "summary": "要件書の変更の影響を見積もり、人が「一部を直す」か「計画からやり直す」かを選ぶ。"
  },
  {
   "path": "evertome/generation/application/requirements_documents.py",
   "summary": "要件書の下書きと確定したバージョンを、入口から読み書きする（#145）。"
  },
  {
   "path": "evertome/generation/application/retries.py",
   "summary": "エージェントのセッションのエラーが続いたときの試し直し（実行・仕上げ・修正で共通）。"
  },
  {
   "path": "evertome/generation/application/review_returns.py",
   "summary": "査読原本から担当別の指摘を作る。進捗の表示用メモは判定に使わない。"
  },
  {
   "path": "evertome/generation/application/revisions.py",
   "summary": "機械の検査の誤りを、修正項目の候補にする（決まった手順なので、プログラムで行う）。"
  },
  {
   "path": "evertome/generation/application/services.py",
   "summary": "本 1 冊ぶんの、外から差し込むもの（保存の置き場、書き出し、要件定義とチャット欄の対話）。"
  },
  {
   "path": "evertome/generation/application/sessions.py",
   "summary": "画面のログインのセッション（#151・#283。ADR 0044）。"
  },
  {
   "path": "evertome/generation/application/site/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/application/site/appendix.py",
   "summary": "付録に差し込む一覧（決まった手順なので、プログラムで作る）。"
  },
  {
   "path": "evertome/generation/application/site/lab_policy.py",
   "summary": "掲載例の Python。生成時と独立 Worker で同じ構文を検査する。"
  },
  {
   "path": "evertome/generation/application/site/lessons.py",
   "summary": "構造化した説明の印を、定義済みの静的教材に展開する。"
  },
  {
   "path": "evertome/generation/application/site/listing_versions.py",
   "summary": "要件書にある Python のバージョンで掲載コードを動かし、結果を検査役に渡す（ADR 0131）。"
  },
  {
   "path": "evertome/generation/application/site/listings.py",
   "summary": "原稿の掲載コードを保持し、設計と照合して固定の実行部品を添える。"
  },
  {
   "path": "evertome/generation/application/site/number_lines.py",
   "summary": "紙面と操作図の共通の初期表示。単位・位置・印の形を自由記述から切り離す。"
  },
  {
   "path": "evertome/generation/application/site/pages.py",
   "summary": "原稿から本のページを組み立てる（決まった手順なので、プログラムで行う）。"
  },
  {
   "path": "evertome/generation/application/site/quality.py",
   "summary": "教材の観測、査読、再構築の対応を保つ。旧設計には証跡を要求しない。"
  },
  {
   "path": "evertome/generation/application/site/rebuild.py",
   "summary": "ページと CSS を一緒に作り直す（#82）。"
  },
  {
   "path": "evertome/generation/application/site/stage_trial.py",
   "summary": "本文を書く前に、設計の動く図だけを仮のページに並べ、読者の画面と同じ部品で動かす。"
  },
  {
   "path": "evertome/generation/application/site/stages.py",
   "summary": "動く図を章のページに置く。コマは手順を動かして作り、読者の画面には描くデータだけを渡す。"
  },
  {
   "path": "evertome/generation/application/source_chapter.py",
   "summary": "許可された原文から引用中心の章を組版する。検査時は原文から再構成する。"
  },
  {
   "path": "evertome/generation/application/stage_guide.py",
   "summary": "動く図（stage）を設計・執筆・検査する役への指示。題材ごとの型は書かない。"
  },
  {
   "path": "evertome/generation/application/status.py",
   "summary": "本をまたいだ状態（#379、ADR 0059）：本ごとに、今どこで何を待っているか。"
  },
  {
   "path": "evertome/generation/application/supervisor.py",
   "summary": "本ごとに「動かしたいか、止めたいか」を持ち、ループのプロセスを起こし・止め・起こし直す。"
  },
  {
   "path": "evertome/generation/application/traces.py",
   "summary": "本 1 冊のトレース（#349）：仕事の単位（章の 1 試行・修正項目の 1 試行）の一覧と、単位 1 つ。"
  },
  {
   "path": "evertome/generation/application/validation.py",
   "summary": "検証器の入力、任意の辞書キーや例外文は、直し方の文と実行の属性に転記しない。"
  },
  {
   "path": "evertome/generation/application/versioning.py",
   "summary": "本のバージョンの記録（#86）の手順：区切りで記録する、画面に記録と控えの状態を出す、控えの先を決める。"
  },
  {
   "path": "evertome/generation/domain/__init__.py",
   "summary": ""
  },
  {
   "path": "evertome/generation/domain/agent_login.py",
   "summary": "エージェントが使うログイン（アプリ専用）の規則。"
  },
  {
   "path": "evertome/generation/domain/auth.py",
   "summary": "だれの要求か（#151。ADR 0044・docs/design/api.md 5 節）。"
  },
  {
   "path": "evertome/generation/domain/book.py",
   "summary": "本 1 冊（一覧に出す名前と置き場所）と、章の進み具合（実行フェーズの progress.json の中身）と、"
  },
  {
   "path": "evertome/generation/domain/changes.py",
   "summary": "本文の差分の規則（#239、ADR 0063）：章の原稿を読むまとまりに分け、まとまりごとに比べる。"
  },
  {
   "path": "evertome/generation/domain/config_version.py",
   "summary": "設定のバージョン（約束 1 のバージョンの印の 1 つ。#512、ADR 0097）。"
  },
  {
   "path": "evertome/generation/domain/design.py",
   "summary": "設計書の形。計画エージェントは構造化した出力でこの形を返す。"
  },
  {
   "path": "evertome/generation/domain/evidence.py",
   "summary": "生成物の実測とモデル呼び出しを照合するための指紋。"
  },
  {
   "path": "evertome/generation/domain/jobs.py",
   "summary": "仕事（job）：受け付けてから裏で動く、数秒より長い処理の記録（#149）。"
  },
  {
   "path": "evertome/generation/domain/layout.py",
   "summary": "本のフォルダの中の置き場所（1 冊 1 フォルダ。books/<本>/）。"
  },
  {
   "path": "evertome/generation/domain/ledger.py",
   "summary": "決めごと台帳：ぶれてはいけないことだけを小さく持ち、執筆に必ず見せる（docs/design/decision-ledger.md）。"
  },
  {
   "path": "evertome/generation/domain/line_contract.py",
   "summary": "固定の数直線で表示できるもの。計画・読者向け説明・実表示の共通契約。"
  },
  {
   "path": "evertome/generation/domain/link_visits.py",
   "summary": "見に行ったリンクの記録（#168）の規則：記録の 1 件、取得の結果の見分け方、URL ごとのまとめ。"
  },
  {
   "path": "evertome/generation/domain/models.py",
   "summary": "役ごとのモデルと、本ごとの「モデルの組み合わせ」（仕様書 12.11、#521）。"
  },
  {
   "path": "evertome/generation/domain/motion.py",
   "summary": "説明ごとに決める「動かし方」。教材の種類を選ぶ前に、読者が頭の中で追う変化から考える。"
  },
  {
   "path": "evertome/generation/domain/motion_checks.py",
   "summary": "「動かし方」と選んだ教材の対応。分かりやすさの判断は査読がし、ここは抜けと食い違いだけを見る。"
  },
  {
   "path": "evertome/generation/domain/node_notes.py",
   "summary": "ループのノードの結果のメモと、章のメモの言い方（#470、ADR 0083）。"
  },
  {
   "path": "evertome/generation/domain/ports.py",
   "summary": "外部とつながるものの約束（Protocol）。"
  },
  {
   "path": "evertome/generation/domain/publishing.py",
   "summary": "公開用の名前（URL のフォルダ名）の規則。本の設定なので生成が持つ。"
  },
  {
   "path": "evertome/generation/domain/resources.py",
   "summary": "要件定義の資料：人が画面から置くファイル（試験ガイドの PDF など。#71）。"
  },
  {
   "path": "evertome/generation/domain/revisions.py",
   "summary": "修正項目（本のフォルダの revise/items.json）。"
  },
  {
   "path": "evertome/generation/domain/series.py",
   "summary": "順序のある観測データ。式の評価や原稿側のプログラムを必要としない。"
  },
  {
   "path": "evertome/generation/domain/sources.py",
   "summary": "本の取得許可。未設定だけを呼び出し側で従来の処理に渡す。"
  },
  {
   "path": "evertome/generation/domain/stage/__init__.py",
   "summary": "動く図（stage）：題材を知らない共通の部品。"
  },
  {
   "path": "evertome/generation/domain/stage/checks.py",
   "summary": "動く図を実際に動かして、設計の約束と照らす。"
  },
  {
   "path": "evertome/generation/domain/stage/frames.py",
   "summary": "手順をつまみの全部の組み合わせで動かし、コマにする。"
  },
  {
   "path": "evertome/generation/domain/stage/program.py",
   "summary": "制限した Python を、時間切れに頼らず止まる形に書き換えて動かす。"
  },
  {
   "path": "evertome/generation/domain/stage/scene.py",
   "summary": "コマに置ける見せ方。並び・木・つながり・表・グラフの 5 つで、題材の名前は持たない。"
  },
  {
   "path": "evertome/generation/domain/stage/spec.py",
   "summary": "動く図の設計の形。題材の名前は持たない。"
  },
  {
   "path": "evertome/generation/domain/triage.py",
   "summary": "台帳の候補の振り分けで使う規則（多数派とみなす倍率、正反対の候補の見分け方）。"
  },
  {
   "path": "evertome/generation/domain/versioning.py",
   "summary": "本のバージョンの記録（#86）の規則：記録に入れないもの、記録の 1 件、控えの状態。"
  },
  {
   "path": "evertome/observability/__init__.py",
   "summary": "観測の基盤（docs/design/observability.md、ADR 0091）。"
  },
  {
   "path": "evertome/observability/adapters/__init__.py",
   "summary": "観測の外とのつながり：記録のファイル。"
  },
  {
   "path": "evertome/observability/adapters/duckdb_queries.py",
   "summary": "記録のファイルを DuckDB でその場で読む（#505。ADR 0092）。"
  },
  {
   "path": "evertome/observability/adapters/span_files.py",
   "summary": "実行のフォルダの記録のファイル（spans.jsonl・live.json・sessions/）を読み書きする（#503・#504）。"
  },
  {
   "path": "evertome/observability/application/__init__.py",
   "summary": "観測の手順：問いごとに記録を読んで答える。"
  },
  {
   "path": "evertome/observability/application/runs.py",
   "summary": "実行 1 つの記録を読んで答える：合計・集計・仕事の単位・スパン・生ログ（#503）。"
  },
  {
   "path": "evertome/observability/application/usage.py",
   "summary": "本をまたいだ費用の問い（#534）。読む元は口で受け取る（今は spans.jsonl、#381 のあとは"
  },
  {
   "path": "evertome/observability/domain/__init__.py",
   "summary": "観測の決まり：仕事の単位の切り方・集計の決まり・記録を読む口。"
  },
  {
   "path": "evertome/observability/domain/aggregation.py",
   "summary": "スパンの記録から集計する（メトリクスは別に記録しない。#503 でエンジンから移した）。"
  },
  {
   "path": "evertome/observability/domain/ports.py",
   "summary": "観測が記録を読む口。"
  },
  {
   "path": "evertome/observability/domain/units.py",
   "summary": "仕事の単位（章の 1 試行など）の切り方（#348・#349。#503 でエンジンの読み手から移した）。"
  },
  {
   "path": "evertome/observability/domain/usage.py",
   "summary": "本をまたいだ、日ごと・本ごとの費用とトークン（#534）。"
  },
  {
   "path": "evertome/workflow/__init__.py",
   "summary": "ワークフロー（旧 engine・graphloop）：グラフで定義したエージェントの作業を、"
  },
  {
   "path": "evertome/workflow/model/__init__.py",
   "summary": "グラフの模型：ノード、エッジ、役、登録簿、結果。実行の仕組みには依存しない。"
  },
  {
   "path": "evertome/workflow/model/graph.py",
   "summary": "グラフの型（ノード、エッジ、グラフ）と、エッジの選び方。"
  },
  {
   "path": "evertome/workflow/model/registry.py",
   "summary": "名前で参照されるものの実体。使う側がここに登録する。"
  },
  {
   "path": "evertome/workflow/model/results.py",
   "summary": "ノードの実行に渡すものと、ノードが返すもの。"
  },
  {
   "path": "evertome/workflow/model/roles.py",
   "summary": "役（エージェントの設定一式）。ノードは役を名前で参照する。"
  },
  {
   "path": "evertome/workflow/model/validation.py",
   "summary": "グラフの定義の検査。問題は全部集めてから 1 回だけ報告する。"
  },
  {
   "path": "evertome/workflow/runtime/__init__.py",
   "summary": "実行の仕組み：実行器、チェックポイント、待ち、停止。"
  },
  {
   "path": "evertome/workflow/runtime/control.py",
   "summary": "止める指示：停止ファイル（ノードの切れ目で止める）とシグナル（すぐ止める）。"
  },
  {
   "path": "evertome/workflow/runtime/limits.py",
   "summary": "エージェントが動けないとき（利用枠の上限・人の対応待ち）の待ち方。"
  },
  {
   "path": "evertome/workflow/runtime/lock.py",
   "summary": "同時に動く実行を 1 つに限るためのロック。"
  },
  {
   "path": "evertome/workflow/runtime/notify.py",
   "summary": "人への通知。止めずに知らせたいこと（長い待ち、続けて動けない、終わった）に使う。"
  },
  {
   "path": "evertome/workflow/runtime/reader.py",
   "summary": "runs/ の実行の状態のファイルを読むだけの層。ダッシュボードはここ以外から実行器に触れない。"
  },
  {
   "path": "evertome/workflow/runtime/run_store.py",
   "summary": "実行ごとのファイル（run.json、graph.json、checkpoint.json、domain.json）。"
  },
  {
   "path": "evertome/workflow/runtime/runner.py",
   "summary": "実行器：ノードを動かし、エッジを選び、チェックポイントを書く。"
  },
  {
   "path": "evertome/workflow/runtime/settings.py",
   "summary": "実行器の設定。"
  },
  {
   "path": "evertome/workflow/tracing/__init__.py",
   "summary": "トレース：エンジンの実行の記録を作る（計装）。名前と形は約束 2（contracts/telemetry.py）。"
  },
  {
   "path": "evertome/workflow/tracing/attributes.py",
   "summary": "エンジンの文脈を、記録の属性にする。"
  },
  {
   "path": "evertome/workflow/tracing/sink.py",
   "summary": "エンジンが記録を渡す口（#504。ADR 0091）。"
  },
  {
   "path": "evertome/workflow/tracing/tracer.py",
   "summary": "スパンを作り、終わったものと開いているものを口（SpanSink）に渡す。OpenTelemetry にも出す。"
  }
 ],
 "classes": {
  "Book": {
   "module": "evertome.generation.domain.book",
   "kind": "class",
   "bases": [],
   "fields": [
    "id: str",
    "name: str",
    "root: Path",
    "simulate: bool",
    "created_at: str",
    "publish_slug: str",
    "former_ids: tuple[str, ...]",
    "site_frozen: bool",
    "experiment: bool",
    "model_lineup: str",
    "problem_set: str",
    "model_snapshot: RoleModels | None"
   ],
   "methods": [
    "paths",
    "to_json()"
   ],
   "summary": "本 1 冊。books/ の下の、book.json があるフォルダ 1 つ。"
  },
  "Progress": {
   "module": "evertome.generation.domain.book",
   "kind": "class",
   "bases": [],
   "fields": [
    "design_version: str",
    "chapters: list[ChapterProgress]",
    "appendices: list[ChapterProgress]",
    "cover: ChapterProgress"
   ],
   "methods": [
    "find(chapter_id)",
    "pages()",
    "next_page()",
    "chapters_settled()",
    "next_todo()",
    "counts()",
    "waiting_count()"
   ],
   "summary": ""
  },
  "ChapterProgress": {
   "module": "evertome.generation.domain.book",
   "kind": "class",
   "bases": [],
   "fields": [
    "id: str",
    "title: str",
    "part_id: str",
    "plan_digest: str",
    "status: ChapterStatus",
    "attempts: int",
    "review_return: dict[str, Any]",
    "note: str",
    "note_code: str",
    "note_values: dict[str, Any]",
    "waiting_for: list[str]"
   ],
   "methods": [
    "status_label"
   ],
   "summary": ""
  },
  "BookPaths": {
   "module": "evertome.generation.domain.layout",
   "kind": "class",
   "bases": [],
   "fields": [
    "root: Path",
    "site_frozen: bool"
   ],
   "methods": [
    "meta_path",
    "requirements_dir",
    "jobs_dir",
    "runs_dir",
    "state_lock_path",
    "stop_file",
    "control_path",
    "design_dir",
    "outline_path",
    "unfinished_plan_path",
    "part_path(part_id)",
    "review_path(round_number)",
    "issues_path",
    "manuscript_dir",
    "chapter_dir(chapter_id)",
    "draft_path(chapter_id)",
    "references_path(chapter_id)",
    "figures_dir",
    "assets_dir",
    "code_dir",
    "site_dir",
    "build_dir",
    "images_dir",
    "page_path(chapter_id)",
    "built_page_path(page_id)",
    "published_page_path(chapter_id)",
    "stylesheet_path",
    "write_dir",
    "progress_path",
    "ledger_path",
    "conflicts_path",
    "finish_dir",
    "finish_state_path",
    "finish_report_path",
    "chat_dir",
    "research_dir",
    "link_visits_path",
    "link_scan_path",
    "verify_dir",
    "revise_dir",
    "revision_items_path",
    "revision_rounds_dir(item_id)",
    "rounds_dir(chapter_id)"
   ],
   "summary": ""
  },
  "LedgerCandidate": {
   "module": "evertome.generation.domain.ledger",
   "kind": "class",
   "bases": [],
   "fields": [
    "kind: LedgerKind",
    "subject: str",
    "value: str",
    "avoid: list[str]",
    "basis: str"
   ],
   "methods": [],
   "summary": "執筆がその章で決めたこと（台帳に入れる候補）。"
  },
  "LedgerEntry": {
   "module": "evertome.generation.domain.ledger",
   "kind": "class",
   "bases": [
    "LedgerCandidate"
   ],
   "fields": [
    "decided_in: str",
    "id: str",
    "status: LedgerStatus",
    "note: str"
   ],
   "methods": [],
   "summary": ""
  },
  "RevisionItem": {
   "module": "evertome.generation.domain.revisions",
   "kind": "class",
   "bases": [],
   "fields": [
    "id: str",
    "source: Source",
    "status: Status",
    "kind: Kind",
    "pages: list[str]",
    "location: str",
    "problem: str",
    "request: str",
    "quoted: bool",
    "created_at: str",
    "updated_at: str",
    "attempts: int",
    "rewrite_base_attempt: int | None",
    "judged: bool",
    "ask: str",
    "history: list[HistoryEntry]"
   ],
   "methods": [
    "status_label",
    "to_json()"
   ],
   "summary": ""
  },
  "Renderer": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "probe_learning(paths, chapter, cases)",
    "probe_stages(paths, chapter, cases, pictures)",
    "verify_programs(worker, examples)",
    "run_versions(versions, policy, examples)",
    "build_stylesheet(paths)",
    "render_figures(paths, sources)"
   ],
   "summary": ""
  },
  "PlanRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "outline()",
    "save_outline(outline)",
    "part(part_id)",
    "save_part(detail)",
    "save_remaining(requirements_version, parts)",
    "remaining(requirements_version)",
    "details()",
    "save_review(round_number, review)",
    "freeze(requirements_version, issues)",
    "write_issues(version, outline, issues)",
    "latest_design()",
    "save_design(requirements_version, outline, parts)"
   ],
   "summary": ""
  },
  "RoundsRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "round_dir(chapter_id, attempt, round_number)",
    "save_round_file(chapter_id, attempt, round_number, name, data)",
    "round_file(chapter_id, attempt, round_number, name)",
    "latest_round_file(chapter_id, name)",
    "materials(chapter_id)",
    "snapshot(chapter_id, attempt, round_number)",
    "write_diff(chapter_id, attempt, round_number)"
   ],
   "summary": "周ごとの記録と、書く前の写しと差分。実行・修正・仕上げで置き場所だけが違う。"
  },
  "ChapterRoundsRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [
    "RoundsRepository"
   ],
   "fields": [],
   "methods": [
    "earlier_review(chapter_id, name)",
    "set_aside_rounds(chapter_id, design_version)"
   ],
   "summary": "実行フェーズの章ごとの周の記録と、書く前の写しと差分（write/rounds/<章>/）。"
  },
  "ProgressRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "progress()",
    "save_progress(progress)"
   ],
   "summary": "実行フェーズの章の進み具合（write/progress.json）。周の記録と写しは持たない（#137）。"
  },
  "LedgerRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "load()",
    "save(entries)",
    "record_conflicts(decided_in, conflicts)"
   ],
   "summary": ""
  },
  "RevisionRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "load()",
    "save(items)"
   ],
   "summary": ""
  },
  "FinishRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "state()",
    "save_state(state)",
    "clear_state()",
    "report()"
   ],
   "summary": ""
  },
  "ConversationRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [
    "dir: Path",
    "busy_path: Path"
   ],
   "methods": [
    "conversation()",
    "append(role, content)",
    "pending_questions()",
    "session_log_path()",
    "activity(limit)"
   ],
   "summary": "会話・セッションの生ログ・考えている最中の印（BUSY）。"
  },
  "IntakeRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [
    "ConversationRepository"
   ],
   "fields": [],
   "methods": [
    "draft()",
    "save_draft(draft)",
    "versions()",
    "latest()",
    "commit(draft)"
   ],
   "summary": "要件定義：会話に加えて、下書きと確定したバージョン。"
  },
  "ChatRepository": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [
    "ConversationRepository"
   ],
   "fields": [],
   "methods": [
    "accepted_proposals()",
    "find_proposal(proposal_id)"
   ],
   "summary": "チャット欄：会話に加えて、修正項目にした案。"
  },
  "AgentDialog": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "async __call__(prompt, request, log_path)"
   ],
   "summary": ""
  },
  "DialogRequest": {
   "module": "evertome.generation.domain.ports",
   "kind": "class",
   "bases": [],
   "fields": [
    "system_prompt: str",
    "allowed_tools: list[str]",
    "model: str | None",
    "max_turns: int",
    "cwd: Path",
    "output_schema: dict[str, Any]",
    "add_dirs: list[Path]",
    "subagents: dict[str, SubAgent]",
    "agent_name: str",
    "source_question: str"
   ],
   "methods": [],
   "summary": "対話の 1 ターンで、エージェントに渡すもの。どう呼ぶか（SDK の設定）は adapters が決める。"
  },
  "DialogReply": {
   "module": "evertome.generation.domain.ports",
   "kind": "class",
   "bases": [],
   "fields": [
    "status: str",
    "structured_output: Any",
    "error_message: str | None",
    "subtype: str | None"
   ],
   "methods": [],
   "summary": ""
  },
  "StateLock": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "hold()"
   ],
   "summary": "本 1 冊の状態のファイルを「読む → 変える → 書く」あいだ、ほかの書き手を待たせる。"
  },
  "BookCatalog": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [
    "books_dir: Path"
   ],
   "methods": [
    "books()",
    "get(book_id)",
    "validate_sources(policy, verify_code)",
    "create(name, simulate, book_id, experiment, model_lineup, model_snapshot, problem_set, sources)",
    "change_id(book, new_id)",
    "rename(book, name)",
    "set_publish_slug(book, slug)",
    "move_to_trash(book)"
   ],
   "summary": "本の一覧。並びは作った日の新しい順。books_dir は本を置くフォルダ（画面に出す）。"
  },
  "LoopLauncher": {
   "module": "evertome.generation.domain.ports",
   "kind": "protocol",
   "bases": [],
   "fields": [],
   "methods": [
    "spawn(book, subcommand, graph)",
    "child_pid(book)",
    "alive(pid)",
    "newest_code_time()"
   ],
   "summary": "本ごとのループのプロセスを起こし、生きているかを見る。"
  },
  "BookServices": {
   "module": "evertome.generation.application.services",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths: BookPaths",
    "meta: BookMetaRepository",
    "files: BookFiles",
    "plan: PlanRepository",
    "progress: ProgressRepository",
    "chapter_rounds: ChapterRoundsRepository",
    "intake: IntakeRepository",
    "resources: ResourceRepository",
    "chat: ChatRepository",
    "ledger: Ledger",
    "revisions: Revisions",
    "finish: Finishing",
    "video_builder: VideoBuilder",
    "renderer: Renderer",
    "finish_snapshot: RoundsRepository",
    "revision_rounds: Callable[[list[str]], RoundsRepository]",
    "lock: StateLock",
    "dialog: AgentDialog",
    "versioning: BookVersioning",
    "link_visits: LinkVisitRepository",
    "jobs: JobRepository",
    "changes: ChangeProbe",
    "config_versions: ConfigVersionStore",
    "source_problem: Callable[[str], str] | None"
   ],
   "methods": [],
   "summary": ""
  },
  "Ledger": {
   "module": "evertome.generation.application.records",
   "kind": "class",
   "bases": [],
   "fields": [
    "repository",
    "lock"
   ],
   "methods": [
    "locked()",
    "all_entries()",
    "entries()",
    "candidates()",
    "save(entries)",
    "behind(outline)",
    "follow(outline)",
    "merge(decided_in, candidates, status)",
    "find(entry_id)",
    "conflicts(entry_id)",
    "approve(entry_id, replace)",
    "reject(entry_id, note)",
    "update(changed)",
    "edit(entry_id, subject, value, avoid)",
    "replace(entry_id, value, avoid)",
    "counts()",
    "record_conflicts(decided_in, conflicts)"
   ],
   "summary": "決めごと台帳（write/ledger.json）。"
  },
  "Revisions": {
   "module": "evertome.generation.application.records",
   "kind": "class",
   "bases": [],
   "fields": [
    "repository",
    "lock"
   ],
   "methods": [
    "locked()",
    "items()",
    "save(items)",
    "find(item_id)",
    "add(source, pages, problem, request, location, quoted, kind)",
    "set_status(item_id, status, note)",
    "edit(item_id, pages, location, request)",
    "unjudged()",
    "apply_judgment(item_id, decision, request, reason)",
    "decline_stale_checks(current)",
    "next_accepted()",
    "release_stale_fixing()",
    "wait_for_chapters(item_id)",
    "release_held(blocked)",
    "start_fixing(item_id, rewrite_attempt)",
    "finish(item_id, fixed, note, max_attempts)",
    "counts()"
   ],
   "summary": "修正項目（revise/items.json）。"
  },
  "Finishing": {
   "module": "evertome.generation.application.records",
   "kind": "class",
   "bases": [],
   "fields": [
    "repository",
    "progress",
    "lock"
   ],
   "methods": [
    "state()",
    "completed()",
    "require_recheck()",
    "mark_completed()",
    "summary()"
   ],
   "summary": "仕上げの状態（finish/state.json）と報告（finish/report.json）。"
  },
  "Supervisor": {
   "module": "evertome.generation.application.supervisor",
   "kind": "class",
   "bases": [],
   "fields": [
    "catalog",
    "launcher",
    "open_book",
    "clock",
    "lock"
   ],
   "methods": [
    "load_state(book)",
    "save_state(book, changes)",
    "start(book, fresh, graph)",
    "start_locked(book, fresh, graph)",
    "restart(book)",
    "restart_locked(book)",
    "stop(book)",
    "move_to_trash(book)",
    "change_id(book, new_id)",
    "run_while_idle(book, action, timer)",
    "busy_reason(book)",
    "present(book)",
    "ensure_present(book)",
    "status(book)",
    "started_before_code_change(book)",
    "code_changed_since(moment)",
    "watched_graph(state, upcoming)",
    "async run_forever(interval)",
    "tick_once()",
    "tick_books(books)",
    "tick_book(book)",
    "tick_book_locked(book)",
    "assets_placed_after_finish(book, state)",
    "revisions_waiting(book, state)",
    "spawn(book, subcommand, graph)",
    "live_pid(book)",
    "latest_run(runs_dir, graph)"
   ],
   "summary": ""
  },
  "BookStatus": {
   "module": "evertome.generation.application.supervisor",
   "kind": "class",
   "bases": [],
   "fields": [
    "desired: Desired",
    "alive: bool",
    "pid: int | None",
    "latest_run: dict[str, Any] | None",
    "graph: str",
    "next_graph: str",
    "design_version: str | None",
    "code_outdated: bool",
    "restarting: bool",
    "message: str",
    "message_code: str | None",
    "message_values: dict[str, str]"
   ],
   "methods": [
    "to_json()"
   ],
   "summary": ""
  },
  "IntakeTurnRunner": {
   "module": "evertome.generation.application.phases.requirements.turn",
   "kind": "class",
   "bases": [],
   "fields": [
    "spec",
    "other_requirements",
    "store",
    "resources",
    "dialog",
    "simulate"
   ],
   "methods": [
    "state()",
    "placed_resources()",
    "add_resource(name, data)",
    "remove_resource(name)",
    "problems(draft)",
    "start()",
    "async answer(answers, text)",
    "edit_draft(draft)",
    "commit()",
    "async next_turn()",
    "request()",
    "prompt(conversation, draft)"
   ],
   "summary": ""
  },
  "ChatTurnRunner": {
   "module": "evertome.generation.application.chat.turn",
   "kind": "class",
   "bases": [],
   "fields": [
    "services",
    "paths",
    "store",
    "dialog",
    "simulate"
   ],
   "methods": [
    "state()",
    "async send(text, answers, page)",
    "usable_pages(proposal)",
    "accept(proposal_id)",
    "carry_out(proposal)",
    "async next_turn(page)",
    "request()",
    "prompt(page)"
   ],
   "summary": ""
  },
  "DomainApp": {
   "module": "evertome.generation.application.loops",
   "kind": "class",
   "bases": [],
   "fields": [
    "name: str",
    "project_root: Path",
    "build_registry: Callable[[], Registry]",
    "settings: RunnerSettings",
    "entry_graph: str",
    "initial_context: Callable[[], dict[str, Any]]",
    "simulation_responder: SimulationResponder | None",
    "fresh_on_version_change: frozenset[str]"
   ],
   "methods": [],
   "summary": ""
  },
  "Library": {
   "module": "evertome.generation.adapters.storage.library",
   "kind": "class",
   "bases": [],
   "fields": [
    "books_dir"
   ],
   "methods": [
    "validate_sources(policy, verify_code)",
    "books()",
    "get(book_id)",
    "folder_names()",
    "id_taken(book_id, moving)",
    "load(root)",
    "create(name, simulate, book_id, experiment, model_lineup, model_snapshot, problem_set, sources)",
    "rename(book, name)",
    "set_publish_slug(book, slug)",
    "change_id(book, new_id)",
    "move_to_trash(book)"
   ],
   "summary": ""
  },
  "ProcessLauncher": {
   "module": "evertome.generation.adapters.process.launcher",
   "kind": "class",
   "bases": [],
   "fields": [
    "processes"
   ],
   "methods": [
    "spawn(book, subcommand, graph)",
    "child_pid(book)",
    "alive(pid)",
    "newest_code_time()"
   ],
   "summary": "subprocess でループを起こす。起こしたプロセスは本ごとに覚えておく。"
  },
  "FileStateLock": {
   "module": "evertome.common.file_lock",
   "kind": "class",
   "bases": [],
   "fields": [
    "path"
   ],
   "methods": [
    "for_path(path)",
    "held",
    "hold()"
   ],
   "summary": ""
  },
  "LedgerFile": {
   "module": "evertome.generation.adapters.storage.ledger",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "load()",
    "save(entries)",
    "record_conflicts(decided_in, conflicts)"
   ],
   "summary": "domain/ports.py の LedgerRepository の実装。"
  },
  "RevisionFile": {
   "module": "evertome.generation.adapters.storage.revisions",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "load()",
    "save(items)"
   ],
   "summary": "domain/ports.py の RevisionRepository の実装。"
  },
  "FinishFile": {
   "module": "evertome.generation.adapters.storage.finish",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "state()",
    "save_state(state)",
    "clear_state()",
    "report()"
   ],
   "summary": "domain/ports.py の FinishRepository の実装。"
  },
  "PlanStore": {
   "module": "evertome.generation.adapters.storage.plan",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "outline()",
    "save_outline(outline)",
    "part(part_id)",
    "save_part(detail)",
    "save_remaining(requirements_version, parts)",
    "remaining(requirements_version)",
    "details()",
    "save_review(round_number, review)",
    "save_design(requirements_version, outline, parts)",
    "freeze(requirements_version, issues)",
    "write_issues(version, outline, issues)",
    "latest_design()"
   ],
   "summary": ""
  },
  "ProgressStore": {
   "module": "evertome.generation.adapters.storage.progress",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "progress()",
    "save_progress(progress)"
   ],
   "summary": "章の進み具合（write/progress.json）。"
  },
  "RoundsStore": {
   "module": "evertome.generation.adapters.storage.progress",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "round_dir(chapter_id, attempt, round_number)",
    "save_round_file(chapter_id, attempt, round_number, name, data)",
    "round_file(chapter_id, attempt, round_number, name)",
    "latest_round_file(chapter_id, name)",
    "materials(chapter_id)",
    "snapshot(chapter_id, attempt, round_number)",
    "write_diff(chapter_id, attempt, round_number)"
   ],
   "summary": "周ごとの記録と、書く前の写しと差分。置き場所（round_dir）と対象（materials）は子が決める。"
  },
  "ChapterRounds": {
   "module": "evertome.generation.adapters.storage.progress",
   "kind": "class",
   "bases": [
    "RoundsStore"
   ],
   "fields": [],
   "methods": [
    "earlier_review(chapter_id, name)",
    "set_aside_rounds(chapter_id, design_version)"
   ],
   "summary": "実行フェーズの章ごとの周の記録（write/rounds/<章>/）。"
  },
  "FinishSnapshot": {
   "module": "evertome.generation.adapters.storage.progress",
   "kind": "class",
   "bases": [
    "RoundsStore"
   ],
   "fields": [],
   "methods": [
    "round_dir(chapter_id, attempt, round_number)",
    "materials(chapter_id)"
   ],
   "summary": "仕上げエージェントが直す前の写しと差分（finish/before、finish/changes.diff）。全ページにわたる。"
  },
  "RevisionRounds": {
   "module": "evertome.generation.adapters.storage.progress",
   "kind": "class",
   "bases": [
    "RoundsStore"
   ],
   "fields": [
    "pages"
   ],
   "methods": [
    "round_dir(chapter_id, attempt, round_number)",
    "materials(chapter_id)"
   ],
   "summary": "修正項目ごとの周の記録（revise/rounds/<項目>/）。写しと差分は、直すページすべてにわたる。"
  },
  "ConversationStore": {
   "module": "evertome.generation.adapters.storage.conversations",
   "kind": "class",
   "bases": [],
   "fields": [
    "dir",
    "conversation_path",
    "sessions_dir",
    "busy_path"
   ],
   "methods": [
    "conversation()",
    "append(role, content)",
    "pending_questions()",
    "session_log_path()",
    "activity(limit)"
   ],
   "summary": "会話・セッションの生ログ・考えている最中の印。"
  },
  "IntakeStore": {
   "module": "evertome.generation.adapters.storage.conversations",
   "kind": "class",
   "bases": [
    "ConversationStore"
   ],
   "fields": [
    "draft_path",
    "versions_dir"
   ],
   "methods": [
    "draft()",
    "save_draft(draft)",
    "versions()",
    "latest()",
    "commit(draft)"
   ],
   "summary": "要件定義の置き場（会話に加えて、下書きと確定したバージョン）。"
  },
  "ChatStore": {
   "module": "evertome.generation.adapters.storage.conversations",
   "kind": "class",
   "bases": [
    "ConversationStore"
   ],
   "fields": [],
   "methods": [
    "accepted_proposals()",
    "find_proposal(proposal_id)"
   ],
   "summary": ""
  },
  "ClaudeDialog": {
   "module": "evertome.generation.adapters.claude.dialog",
   "kind": "class",
   "bases": [],
   "fields": [
    "session_runner"
   ],
   "methods": [
    "async __call__(prompt, request, log_path)",
    "async traced(parent, prompt, request, log_path)"
   ],
   "summary": ""
  },
  "AgentNodeExecutor": {
   "module": "evertome.generation.adapters.claude.executor",
   "kind": "class",
   "bases": [],
   "fields": [
    "project_root",
    "session_runner"
   ],
   "methods": [
    "preflight(registry, graph_names)",
    "async __call__(node_context, role)"
   ],
   "summary": ""
  },
  "ToolHooks": {
   "module": "evertome.generation.adapters.claude.hooks",
   "kind": "class",
   "bases": [],
   "fields": [
    "project_root: Path",
    "protected_paths: list[Path]",
    "role_name: str",
    "tracer: Tracer",
    "agent_span: Span",
    "open_tool_spans: dict[str, Span]",
    "denied: list[dict[str, Any]]",
    "skills_used: list[str]",
    "tool_end_times: list[str]"
   ],
   "methods": [
    "violation(tool_name, tool_input)",
    "display_path(path)",
    "async pre_tool_use(input_data, tool_use_id, context)",
    "async post_tool_use(input_data, tool_use_id, context)",
    "async post_tool_use_failure(input_data, tool_use_id, context)",
    "close_tool_span(input_data, tool_use_id, status, error)",
    "close_leftovers()",
    "as_options_hooks()"
   ],
   "summary": ""
  },
  "BrowserRenderer": {
   "module": "evertome.generation.adapters.rendering.browser",
   "kind": "class",
   "bases": [],
   "fields": [
    "figure_timeout_seconds: int",
    "offline: bool"
   ],
   "methods": [
    "probe_learning(paths, chapter, cases)",
    "probe_stages(paths, chapter, cases, pictures)",
    "verify_programs(worker, examples)",
    "run_versions(versions, policy, examples)",
    "build_stylesheet(paths)",
    "render_figures(paths, sources)"
   ],
   "summary": ""
  },
  "SimulatedRenderer": {
   "module": "evertome.generation.adapters.fake.rendering",
   "kind": "class",
   "bases": [],
   "fields": [],
   "methods": [
    "probe_learning(paths, chapter, cases)",
    "probe_stages(paths, chapter, cases, pictures)",
    "verify_programs(worker, examples)",
    "run_versions(versions, policy, examples)",
    "build_stylesheet(paths)",
    "render_figures(paths, sources)"
   ],
   "summary": "作り物の本：CSS と PNG を作ったことにする。"
  },
  "SimulatedSession": {
   "module": "evertome.generation.adapters.fake.session",
   "kind": "class",
   "bases": [],
   "fields": [
    "responder",
    "seconds_per_step",
    "random"
   ],
   "methods": [
    "async __call__(prompt, options, log_path)",
    "async model_turn(index, write)",
    "async tool_call(options, tool_name, tool_input, write)"
   ],
   "summary": ""
  },
  "BookRenderer": {
   "module": "evertome.entrypoints.bootstrap",
   "kind": "class",
   "bases": [],
   "fields": [
    "paths"
   ],
   "methods": [
    "chosen()",
    "probe_learning(paths, chapter, cases)",
    "probe_stages(paths, chapter, cases, pictures)",
    "verify_programs(worker, examples)",
    "run_versions(versions, policy, examples)",
    "build_stylesheet(paths)",
    "render_figures(paths, sources)"
   ],
   "summary": "本ごとに、本物か作り物の書き出しを選ぶ。作り物の本（book.json の simulate）は道具を使わない。"
  },
  "ApiContext": {
   "module": "evertome.entrypoints.api.deps",
   "kind": "class",
   "bases": [],
   "fields": [
    "catalog: BookCatalog",
    "supervisor: Supervisor",
    "guard: RequestGuard",
    "open_book: Callable[[Path], BookServices]",
    "delivery: Delivery",
    "login: AgentLogin",
    "backup_repositories: BackupRepositories",
    "verifier: TokenVerifier",
    "audit: AuditLog",
    "browser_login: BrowserLogin | None",
    "evaluations: Evaluations | None",
    "usage: DailyUsageQuery | None",
    "problem_sets: ProblemSetLibrary",
    "discover: Callable[[], Coroutine[Any, Any, tuple[tuple[Candidate, ...], dict[str, str]]]]",
    "sessions: Sessions",
    "pending_logins: PendingLogins",
    "jobs: JobBoard | None",
    "job_queue: JobQueue | None",
    "intake_jobs: JobLane",
    "chat_jobs: JobLane",
    "evaluation_jobs: JobLane",
    "delivery_jobs: JobLane",
    "import_jobs: JobLane",
    "events: EventLog",
    "watcher: ChangeWatcher",
    "started_at: float"
   ],
   "methods": [
    "async discover()",
    "board",
    "renew_session(refresh_token)",
    "server_state()",
    "worker_running()",
    "services_by_id(book_id)",
    "code_outdated()",
    "services(book)",
    "book_or_404(book_id)"
   ],
   "summary": ""
  },
  "JobLane": {
   "module": "evertome.entrypoints.api.jobs",
   "kind": "class",
   "bases": [],
   "fields": [
    "board: JobBoard",
    "kinds: tuple[JobKind, ...]",
    "services_of: Callable[[str], BookServices]"
   ],
   "methods": [
    "busy(book_id)",
    "error(book_id)",
    "start(book_id, kind, params, idempotency_key)"
   ],
   "summary": ""
  },
  "JobBoard": {
   "module": "evertome.generation.application.jobs",
   "kind": "class",
   "bases": [],
   "fields": [
    "queue: JobQueue",
    "wake: Callable[[], None]"
   ],
   "methods": [
    "wake()",
    "active(services, kinds)",
    "latest(services, kinds)",
    "accept(services, book_id, kind, params, lane, idempotency_key)",
    "cancel(services, job_id)"
   ],
   "summary": "API の側：仕事を受け付けて記録し、列に積む。取り消しを頼む。仕事は動かさない。"
  },
  "Worker": {
   "module": "evertome.generation.application.jobs",
   "kind": "class",
   "bases": [],
   "fields": [
    "queue: JobQueue",
    "services_of: Callable[[str], BookServices]",
    "handlers: Mapping[JobKind, Handler]",
    "worker_id: str",
    "clock: Callable[[], float]",
    "lease_seconds: float",
    "stop_when_idle: Callable[[], bool]",
    "tasks: dict[str, asyncio.Task]"
   ],
   "methods": [
    "stop_when_idle()",
    "async tick()",
    "start(claim)",
    "fail_orphans()",
    "async run(services, book_id, job)",
    "async drain()",
    "async run_forever(poll_seconds, wake)"
   ],
   "summary": "ワーカーの側：列から仕事を借りて、種類ごとの手順で動かし、結果を記録する。"
  },
  "RequestGuard": {
   "module": "evertome.entrypoints.api.security",
   "kind": "class",
   "bases": [],
   "fields": [
    "port: int",
    "extra_hosts: tuple[str, ...]"
   ],
   "methods": [
    "hosts",
    "check_host(request)",
    "origin_allowed(origin)",
    "is_local(request)"
   ],
   "summary": "受け付ける名前と送り元。port は画面のサーバーが待ち受けるポート。"
  },
  "Graph": {
   "module": "evertome.workflow.model.graph",
   "kind": "class",
   "bases": [],
   "fields": [
    "name: str",
    "version: str",
    "entry: str",
    "nodes: tuple[Node, ...]",
    "edges: tuple[Edge, ...]",
    "label: str",
    "own_trace: bool"
   ],
   "methods": [
    "node(node_id)",
    "edges_from(node_id)",
    "to_json()"
   ],
   "summary": ""
  },
  "Node": {
   "module": "evertome.workflow.model.graph",
   "kind": "class",
   "bases": [],
   "fields": [
    "id: str",
    "kind: NodeKind",
    "outcomes: tuple[str, ...]",
    "label: str",
    "role: str | None",
    "function: str | None",
    "subgraph: str | None",
    "exports: tuple[str, ...]"
   ],
   "methods": [],
   "summary": ""
  },
  "Edge": {
   "module": "evertome.workflow.model.graph",
   "kind": "class",
   "bases": [],
   "fields": [
    "source: str",
    "on: str",
    "target: str",
    "when: str | None",
    "label: str"
   ],
   "methods": [
    "name"
   ],
   "summary": ""
  },
  "Registry": {
   "module": "evertome.workflow.model.registry",
   "kind": "class",
   "bases": [],
   "fields": [
    "functions: dict[str, FunctionNode]",
    "conditions: dict[str, Condition]",
    "roles: dict[str, Role]",
    "graphs: dict[str, Graph]",
    "domain_view: DomainView | None"
   ],
   "methods": [
    "add_graph(graph)",
    "add_role(role)",
    "function(name)",
    "condition(name)",
    "describe()"
   ],
   "summary": ""
  },
  "Role": {
   "module": "evertome.workflow.model.roles",
   "kind": "class",
   "bases": [],
   "fields": [
    "name: str",
    "allowed_tools: tuple[str, ...]",
    "prompt: PromptBuilder",
    "skills: tuple[str, ...]",
    "required_skills: tuple[str, ...]",
    "protected_paths: PathsResolver | None",
    "shared_paths: PathsResolver | None",
    "output_schema: dict[str, Any] | None",
    "output_handler: OutputHandler | None",
    "model: str | None",
    "max_turns: int | None",
    "max_budget_usd: float | None",
    "setting_sources: tuple[str, ...]",
    "permission_mode: str",
    "description: str",
    "sandbox: dict[str, Any] | None",
    "extra_domains: DomainsResolver | None",
    "env: dict[str, str]"
   ],
   "methods": [
    "sandbox_for(node_context)",
    "describe()"
   ],
   "summary": ""
  },
  "NodeContext": {
   "module": "evertome.workflow.model.results",
   "kind": "class",
   "bases": [],
   "fields": [
    "run_id: str",
    "graph_name: str",
    "node_id: str",
    "context: Context",
    "project_root: Path",
    "run_dir: Path",
    "span: Span",
    "services: Any",
    "run_attributes: dict[str, Any]"
   ],
   "methods": [
    "session_log_path(label)"
   ],
   "summary": "ノードに渡す情報。文脈は写しなので、ノードが書き換えても実行器には響かない。"
  },
  "NodeResult": {
   "module": "evertome.workflow.model.results",
   "kind": "class",
   "bases": [],
   "fields": [
    "outcome: str",
    "updates: Context",
    "attributes: dict[str, Any]",
    "note: str",
    "note_code: str",
    "note_values: dict[str, Any]"
   ],
   "methods": [],
   "summary": ""
  },
  "Runner": {
   "module": "evertome.workflow.runtime.runner",
   "kind": "class",
   "bases": [],
   "fields": [
    "registry",
    "project_root",
    "settings",
    "agent_executor",
    "store",
    "control",
    "sleep",
    "clock",
    "notifier",
    "services"
   ],
   "methods": [
    "async start(graph_name, context)",
    "async resume(run_id)",
    "preflight(graph_name)",
    "async execute(record, checkpoint)",
    "finish(state, status, span_status)",
    "async loop(state)",
    "open_frame_spans(state)",
    "start_graph_span(state, frame, parent)",
    "start_node_span(state, graph, node, frame, save)",
    "enter_subgraph(state, graph, node)",
    "leave_graph(state, end_node)",
    "async run_with_waits(state, graph, node, node_span)",
    "async run_node(state, graph, node, node_span)",
    "async wait_for_limit(state, limited, consecutive, node_span)",
    "complete_node(state, graph, node, result, node_span)",
    "write_domain(run_id)"
   ],
   "summary": ""
  },
  "RunStore": {
   "module": "evertome.workflow.runtime.run_store",
   "kind": "class",
   "bases": [],
   "fields": [
    "runs_dir"
   ],
   "methods": [
    "new_run_id(graph_name)",
    "run_dir(run_id)",
    "save_run(record)",
    "load_run(run_id)",
    "save_checkpoint(run_id, checkpoint)",
    "load_checkpoint(run_id)",
    "save_graph(run_id, description)",
    "save_domain(run_id, table)"
   ],
   "summary": ""
  },
  "RunRecord": {
   "module": "evertome.workflow.runtime.run_store",
   "kind": "class",
   "bases": [],
   "fields": [
    "run_id: str",
    "graph: str",
    "graph_version: str",
    "status: RunStatus",
    "started_at: str",
    "updated_at: str",
    "ended_at: str | None",
    "outcome: str | None",
    "error: str | None",
    "wait_until: str | None",
    "wait_reason: str | None",
    "wait_code: str | None",
    "wait_values: dict[str, str]",
    "resumed_at: list[str]"
   ],
   "methods": [],
   "summary": ""
  },
  "Checkpoint": {
   "module": "evertome.workflow.runtime.run_store",
   "kind": "class",
   "bases": [],
   "fields": [
    "frames: list[Frame]",
    "step: int",
    "edge_counts: dict[str, int]",
    "current: dict[str, Any] | None"
   ],
   "methods": [
    "to_json()",
    "from_json(data)"
   ],
   "summary": ""
  },
  "Frame": {
   "module": "evertome.workflow.runtime.run_store",
   "kind": "class",
   "bases": [],
   "fields": [
    "graph: str",
    "node: str",
    "context: Context",
    "trace_id: str | None"
   ],
   "methods": [],
   "summary": "グラフの入れ子 1 段。子グラフに入るたびに 1 段積む。"
  },
  "RunReader": {
   "module": "evertome.workflow.runtime.reader",
   "kind": "class",
   "bases": [],
   "fields": [
    "runs_dir"
   ],
   "methods": [
    "run_dir(run_id)",
    "list_runs()",
    "detail(run_id)",
    "signature(run_id)"
   ],
   "summary": ""
  },
  "Tracer": {
   "module": "evertome.workflow.tracing.tracer",
   "kind": "class",
   "bases": [],
   "fields": [
    "run_dir",
    "sink",
    "trace_id",
    "open_spans",
    "lock",
    "otel_tracer"
   ],
   "methods": [
    "start_span(name, kind, parent, attributes, start_time, new_trace)",
    "finish(span)",
    "refresh_live()",
    "end_all_open(status)"
   ],
   "summary": ""
  },
  "Span": {
   "module": "evertome.workflow.tracing.tracer",
   "kind": "class",
   "bases": [],
   "fields": [
    "tracer: Tracer",
    "trace_id: str",
    "span_id: str",
    "parent_span_id: str | None",
    "name: str",
    "start_time: str",
    "attributes: dict[str, Any]",
    "events: list[dict[str, Any]]",
    "links: list[dict[str, str]]",
    "end_time: str | None",
    "status: SpanStatus | None",
    "otel_span: trace.Span"
   ],
   "methods": [
    "is_open",
    "set_attributes(attributes)",
    "add_link(other)",
    "add_event(name, attributes)",
    "end(status, error_type, end_time)",
    "end_otel_span(error_type)",
    "to_record()"
   ],
   "summary": ""
  }
 }
};
