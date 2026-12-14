# 0051. 見た目の決まりは shadcn/ui の名前で 1 か所に持ち、基本の部品は Base UI 版を手元に置く

- 日付：2026-12-12
- 状態：採用（#369）。決定 2 の「CLI が届かないときは手で置き換える」は [0080](0080-shadcn-parts-via-cli.md) で置き換えた（CLI で入れる）。決定 1 の「画面は暗い色だけ」は [0094](0094-light-beige-theme-semantic-colors-only.md) で置き換えた（明るいベージュの地）

## 状況

[0049](0049-standard-web-foundation-libraries.md) で、部品集は shadcn/ui（Base UI）にすると決めた。入れるにあたって、次を決める必要があった。

- 見た目の決まり（色・角の丸み）を、どんな名前でどこに持つか。今はページごとに `cyan-400`・`white/10` などの色の値を直接書いている（同じ「二番目のボタン」でも形が違う）
- shadcn/ui の CLI は部品を外の置き場（ui.shadcn.com）から取ってくるが、開発の場所によっては届かない
- 今の `components/ui/` に `Badge.tsx`・`Card.tsx` があり、shadcn/ui の `badge.tsx`・`card.tsx` と名前がぶつかる（Mac のファイルの名前は大文字と小文字を分けない）
- 部品のアクセシビリティを、どこで確かめるか

## 決定

1. 見た目の決まりは `web/src/styles.css` の 1 か所に持つ。名前は shadcn/ui と同じ意味の名前（`background`・`primary`・`muted-foreground`・`destructive`・`border`・`ring` など）に、`success`・`warning` を足す。画面は暗い色だけにする（`html` に `dark`）
2. 基本の部品は、shadcn/ui の Base UI 版（`bases/base`）に、見た目の組 style-vega を当てたものを `web/src/components/ui/` に小文字の名前で置く。CLI が届かないときは、GitHub の置き場から取り、CLI と同じ置き換え（`cn-*` のクラスを中身にする）を手でする。取り込んだあとは、手元のコードとして直してよい
3. ぶつかる前からの部品は名前を変える：`Card` → `Panel`（題と操作のある欄）、`Badge.tsx` → `StatusBadge.tsx`
4. 部品ごとに、描いて確かめるテスト（Vitest＋Testing Library＋jsdom）と axe を `npm run test` に入れる。CI のワークフローは変えない（画面のジョブが `npm run check` を動かす）
5. 表の並べ替え・絞り込み（TanStack Table）と、部品の見本（Storybook）は別の Issue にする（#371・#372）

## 理由

- 意味の名前にすると、ページは「何のための色か」だけを書き、値は 1 か所で変えられる。shadcn/ui と同じ名前なら、あとから足す部品もそのまま合う
- shadcn/ui は部品を「手元に持つ」形なので、取り込み方が CLI でも手でも、手元のコードは同じになる。届かない場所でも止まらない
- Mac で名前がぶつかると、git の取り出しで片方が消える。名前を変えておく方が安全
- 部品のアクセシビリティは、部品の段で確かめる方が、ページの段で見つけるより安く直せる。jsdom では色の見え方を計れないので、その規則だけは Playwright の画面テストに任せる
- 一度に全部を入れると PR が大きくなり、列（[0041](0041-serial-automerge-queue.md)）で長く止まる

## ほかの案

- 色の値を直接書き続ける：形がページごとにぶれ続ける
- 自前の名前（`ink`・`panel` など）を広げる：shadcn/ui の部品を入れるたびに名前を読み替えることになる。前からの名前は図の色などに残す
- Radix 版の shadcn/ui：0049 で Base UI 版に決めた（同じ人たちが作り、続けて手が入っている）
- 部品を npm の部品集（MUI など）にする：0049 で見送った

## 結果

- `web/src/styles.css`（決まり）、`web/src/components/ui/{alert,badge,button,card,dialog,input,table,tabs,textarea}.tsx`、`web/src/lib/cn.ts`
- テスト：`web/src/components/ui/kit.test.tsx`（部品と axe）、`tokens.test.ts`（部品が使う色の名前が全部決めてあるか）
- 設計書は [design/components.md](../design/components.md)
- ページの置き換えは #370 から。移るあいだは、前の色の書き方と新しい部品が並ぶ

## 出典

- shadcn/ui「Theming」 https://ui.shadcn.com/docs/theming
- Base UI https://base-ui.com/
- axe-core https://github.com/dequelabs/axe-core
- Testing Library「Guiding Principles」 https://testing-library.com/docs/guiding-principles
