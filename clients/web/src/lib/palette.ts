// グラフ（チャート）の系列色。明るい地（ベージュ）で見分けられる濃さにする（#510）。styles.css の --series-1〜4 と同じ値。
// UI の状態色（実行中の水色など）とは分ける。
export const SERIES = {
  input: "#2f6fc4",
  cacheRead: "#c2410c",
  cacheCreation: "#0f7d5c",
  output: "#a16207",
} as const;

export const SINGLE = "#2f6fc4";

export const AXIS = { grid: "rgba(70,50,20,0.10)", tick: "#5e5a52" } as const;
