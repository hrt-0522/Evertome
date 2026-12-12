# 0049. 画面の土台（場所・データの取得・部品）は定番の既製のものに任せる

- 日付：2026-12-12
- 状態：採用（推奨の組み合わせで進め、本人の確認待ち。#351）。画面の場所の形と openapi-react-query は [0050](0050-query-cache-invalidated-by-events.md) で一部を置き換えた

## 状況

画面（`web/`）は React 19・TypeScript・Vite・Tailwind CSS 4・React Flow・Recharts を使っているが、画面の土台を自作している（2026-12-11 に確かめた。#351）。

- 画面の場所：`web/src/lib/router.ts` が `#` のあとを自分で読む
- データの取得：`web/src/api/client.ts` と、ページごとの `useState`／`useEffect`
- 部品：`components/ui/` に少し。部品集はない
- API の型：手書きの `types.ts` と、OpenAPI から作った `schema.d.ts` が並んでいる
- 画面の動きのテスト（Playwright）はまだない

[0048](0048-two-level-navigation-and-path-urls.md) で、案内を 2 段にし URL をパスにし、ページを 5 つの型にそろえると決めた。これを自作の土台のまま作ると、型の抜け・アクセシビリティの抜けを自分で埋め続けることになる。

## 決定

役目ごとに、次の既製のものを使う。一度に全部替えず、ページ単位で置き換える（順番は [design/ui.md](../design/ui.md) 11 節）。

| 役目 | 使うもの | 実装の Issue |
| --- | --- | --- |
| データの取得と控え | TanStack Query＋openapi-fetch（つなぎに openapi-react-query） | #352 |
| 画面の場所 | TanStack Router（ファイルで場所を決める形。URL の値と検索の条件に型が付く） | #353 |
| 部品集 | shadcn/ui（Base UI。コードを手元に持ち、Tailwind のまま使う） | #354 |
| 表 | TanStack Table | #354 |
| 入力 | React Hook Form＋Zod | 入力を作り直すとき |
| テスト | 部品は Vitest＋Testing Library、流れと見た目は Playwright | #352〜#354 |

- 本の見せ方（ループの図・トレースの読み方・関門の判定の出し方）は、今までどおり自作する。
- `/events` の知らせは、TanStack Query の控えを「その資源だけ読み直す」に使う（`useEvents` の 1 か所から `invalidateQueries`）。

## 理由

- [0046](0046-keep-own-workflow-engine.md) の線に当てはめた。画面の土台（場所・取得・部品）は、間違えやすく（型の抜け、キーボード・読み上げの対応）、自作しても学びの中心ではない。だから既製に任せる。本の見せ方は学びの中心なので自作する。
- TanStack Query は、控え・読み直し・失敗のやり直し・読み込み中の状態をそろえて持つ。今ページごとに書いている `useState`／`useEffect` がなくなる。openapi-fetch は `schema.d.ts` だけで呼び出しに型が付き、手書きの `types.ts` をなくせる（本人の「型の抜けを先回りして潰す」）。
- TanStack Router は、パスの値とクエリ文字列（絞り込み・ページ送りの位置）に型が付き、0048 の「絞り込みを URL に持つ」とよく合う。
- shadcn/ui は部品のコードを手元に持つ形で、Tailwind のまま使える。2026-07 から新しい作りの既定が Base UI になり、作る側もそれを勧めている（Radix も続けて支える）。キーボードと読み上げの扱いは Base UI に任せ、WCAG 2.2 AA（ui.md 8 節）を満たしやすい。

## ほかの案

- **SWR**：取得には足りるが、変更（mutation）と控えの読み直しの扱いが TanStack Query より薄い。
- **React Router**：広く使われているが、URL の値とクエリ文字列の型付けは TanStack Router のほうが強い。
- **Cloudscape（AWS の部品集）**：SaaS の画面の型にいちばん近いが、見た目と部品が AWS の形に固まり、Tailwind と並べにくい。ページの型の考え方だけ借りる（0048）。
- **React Aria**：アクセシビリティは強いが、見た目を全部自分で付ける量が多い。
- **shadcn/ui を Radix で**：今は Base UI が既定で勧められているので、新しく入れるなら Base UI にした。
- **自作のまま**：上の理由でやめた。

## 結果

- [architecture/build-vs-buy.md](../architecture/build-vs-buy.md) の「画面」の 1 行を役目ごとの行に分けた。
- [design/clients/web.md](../design/clients/web.md) 7 節に、使うものを書いた。
- 本人が別の組み合わせを選んだら、この ADR を置き換える ADR を足す。

## 出典

- TanStack Router https://tanstack.com/router/latest
- openapi-react-query（openapi-fetch と TanStack Query のつなぎ） https://www.npmjs.com/package/openapi-react-query
- shadcn/ui「Base UI is now the default」（2026-07） https://ui.shadcn.com/docs/changelog/2026-07-base-ui-default
- shadcn/ui「Tailwind v4」 https://ui.shadcn.com/docs/tailwind-v4
