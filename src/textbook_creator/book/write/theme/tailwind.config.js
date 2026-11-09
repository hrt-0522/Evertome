/** 本のページと図の共通のテーマ（Tailwind v3）。content は書き出すときにプログラムが足す。 */
// 色は「意味」で決める。図とページで同じテーマを使う。
module.exports = {
  content: [],
  theme: {
    extend: {
      colors: {
        ink: { DEFAULT: "#1c2030", muted: "#5b6275", line: "#d9dde6" },
        paper: { DEFAULT: "#f7f8fa", surface: "#ffffff" },
        main: { DEFAULT: "#3e63dd", soft: "#e7edfc" },
        sub: { DEFAULT: "#0f8a7a", soft: "#e2f4f1" },
        data: { DEFAULT: "#b8780e", soft: "#fbf1df" },
        person: { DEFAULT: "#d93d42", soft: "#fbe6e6" },
        external: { DEFAULT: "#767c8c", soft: "#eceef2" },
        extra: { DEFAULT: "#6e56cf", soft: "#eeeafb" }, // 5 つで足りないときの 6 つ目の意味
        accent: { DEFAULT: "#c2410c", ink: "#ffffff" },
      },
      fontFamily: {
        sans: ['"Noto Sans JP Variable"', '"Hiragino Sans"', '"Noto Sans CJK JP"', "sans-serif"],
        mono: ['"SF Mono"', "Menlo", '"DejaVu Sans Mono"', "monospace"],
      },
      maxWidth: { prose: "none" },
    },
  },
  plugins: [],
};
