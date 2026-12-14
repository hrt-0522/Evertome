// グラフ（チャート）の系列色。暗い背景で色覚の差を検証済み（validate_palette.js で全項目 PASS）。
// UI の状態色（実行中の水色など）とは分ける。
export const SERIES = {
  input: "#3987e5",
  cacheRead: "#d95926",
  cacheCreation: "#199e70",
  output: "#c98500",
} as const;

export const SINGLE = "#3987e5";

export const AXIS = { grid: "rgba(148,163,184,0.10)", tick: "#64748b" } as const;
