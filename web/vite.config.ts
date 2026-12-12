import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// ビルドした画面は Python のパッケージの中に置き、FastAPI が配る
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // 画面の場所はふつうのパス（/books/...）。どの深さのページからも同じファイルを読むよう、根からのパスにする（#353）
  base: "/",
  build: {
    outDir: "../src/textbook_creator/entrypoints/api/static",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1500,
  },
  // 開発用の画面（npm run dev）。番号は固定し、使われていたら別の番号に逃げずに止める
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
});
