# 0080. shadcn/ui の基本の部品は、CLI で入れたままの形で持ち、上流との差を CLI で見る

- 日付：2026-12-12
- 状態：採用（#400）。[0051](0051-design-tokens-and-shadcn-kit.md) の決定 2 のうち「CLI が届かないときは GitHub から取り、置き換えを手でする」を置き換える。0051 のほかの決定はそのまま

## 状況

[0051](0051-design-tokens-and-shadcn-kit.md) では、クラウドの開発環境が ui.shadcn.com に届かなかったため、基本の部品（`web/src/components/ui/` の小文字の 10 ファイル）を GitHub の置き場から取り、CLI がする置き換え（`cn-*` のクラスを中身にする）を手でした。`web/components.json` もなく、CLI の `add`・`add --diff` がそもそも使えなかった。

今は開発環境から ui.shadcn.com に届く。CLI（4.24.1）の出力と手で写した部品を比べると、次の差があった。

- クラスの中身は、1 か所を除いて同じだった。違ったのは `CardContent` で、上流は `flex flex-col gap-3` を持つ（手で写した方にはなかった）
- クラスの並びが CLI と違う（手の置き換えは並べ替えていない）。`tabs.tsx` の 2 つのクラスに、置き換えの跡の空白が先頭に残っていた
- import の先（`../../lib/cn`・`./button`）と、prettier の整形（セミコロンなど）が CLI と違う
- 手で直した点は 1 つ：閉じるボタンの言葉を今の言語にする（`CloseText`、#435）

このままでは、上流の直し（アクセシビリティの修正など）を取り込むときに、差が整形と並びの違いに埋もれて読めない。

## 決定

1. `web/components.json` を置く。style は `base-vega`（Base UI 版・style-vega）、置き場所は今のまま（`@/components/ui`）、`cn` は `@/lib/cn`、色は `src/styles.css`
2. CLI が出す `@/` の import のために、`tsconfig.json` に `paths`（`@/*` → `./src/*`）を足し、Vite は `resolve.tsconfigPaths` でそれを読む
3. 10 の部品は CLI で入れ直し、CLI の出したままの形で持つ。prettier はこの 10 ファイルを整形しない（`.prettierignore`）。手で直すのは本当に要るところだけにし、その行に「手で直した点」と書く。今は閉じるの言葉（`dialog.tsx`・`sheet.tsx`）だけ
4. CLI は `npm run ui -- add <部品>`（版を `shadcn@4.24.1` に固定）、上流との差は `npm run ui:diff` で見る。差が「手で直した点」だけなら揃っている
5. 形が外れていないかは `web/src/components/ui/shadcn.test.ts` が確かめる（ネットには出ない）：components.json の中身、`@/` が `src/` を指すこと、10 ファイルが prettier から外れていること、`cn` を `"cn"` から・ほかの部品を `@/components/ui` から読むこと、クラスの前後に空白がないこと、`ui:diff` が 10 の部品を全部見ること

## 理由

- shadcn/ui は部品を手元に持つ形なので、取り込んだあとに直すのは正しい。けれども「取り込み方」が手だと、誤り（`CardContent` の抜けや空白の跡）に気づけず、上流の直しも読めない。CLI の出したままなら、`add --diff` の差がそのまま「うちが直した点」になる
- 整形を prettier に任せると、差のほとんどがセミコロンと並びになる。部品のファイルは CLI の形で持ち、自分たちの部品（大文字のファイル）とページだけを整形する
- 上流との比べをテストに入れると、上流が変わるたびに CI が落ち、ネットにも頼る。比べは人が `ui:diff` で見て、テストは「CLI の形から外れていないか」だけを見る
- CLI の版を固定すると、出す形（`cn` の import など。[0077](0077-cn-package-for-class-merging.md)）が勝手に変わらない。上げるときは版を変えて `ui:diff` を見る

## ほかの案

- 手で写すのを続け、手で比べる：比べる手間が毎回かかり、誤りが残る（実際に残っていた）
- 部品も prettier で整形する：`add --diff` が整形の差で埋まる
- 上流との差を CI で毎回比べる：上流の変更で、うちの変更と関係なく CI が落ちる

## 結果

- `web/components.json`、`web/tsconfig.json`（`paths`）、`web/vite.config.ts`（`resolve.tsconfigPaths`）、`web/.prettierignore`、`web/package.json`（`ui`・`ui:diff`）
- 10 の部品を CLI の出力にした。見た目の差は `CardContent` の `flex flex-col gap-3` だけ（ページでは使っていない）
- テスト：`web/src/components/ui/shadcn.test.ts`。部品のテスト（`kit.test.tsx`）・axe・画面のテストは通り続ける
- 設計書は [design/components.md](../design/components.md)

## 出典

- shadcn/ui「CLI」 https://ui.shadcn.com/docs/cli
- shadcn/ui「components.json」 https://ui.shadcn.com/docs/components-json
- shadcn/ui「Vite」 https://ui.shadcn.com/docs/installation/vite
- Vite「resolve.tsconfigPaths」 https://vite.dev/config/shared-options#resolve-tsconfigpaths
