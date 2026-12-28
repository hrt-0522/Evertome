import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// ビルドした画面はこのフォルダの dist に置く。サーバーのフォルダには書き出さない（#496）。
// サーバーは手元のビルド（dist）があればそれを、なければ Release から受け取ったものを配る
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // tsconfig.json の paths（@/ → src/）を読む。shadcn の CLI が出す部品は @/components/ui/... から読む（#400）
  resolve: { tsconfigPaths: true },
  // 画面の場所はふつうのパス（/books/...）。どの深さのページからも同じファイルを読むよう、根からのパスにする（#353）
  base: "/",
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 1500,
  },
  // 部品を描くテスト（*.test.tsx）は jsdom で動かす。下ごしらえは src/test/setup.ts（#369）
  test: { setupFiles: ["src/test/setup.ts"], css: true },
  // 開発用の画面（npm run dev）。番号は固定し、使われていたら別の番号に逃げずに止める
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": "http://127.0.0.1:8765", "/lab-v1": "http://127.0.0.1:8765" },
  },
});
