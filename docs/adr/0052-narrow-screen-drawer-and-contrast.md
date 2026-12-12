# 0052. 狭い画面では案内を引き出しにたたみ、文字の見え方の比は 4.5 以上にする

- 日付：2026-12-12
- 状態：採用（#370）

## 状況

[0048](0048-two-level-navigation-and-path-urls.md) で、狭い画面では左の案内を隠しボタンで開くと決めたが、作っていなかった。幅 375 px（iPhone）で開くと、左の案内が幅の多くを占め、本文が細くなっていた（2026-12-12 に Mac の画面で確かめた）。

主な画面を axe で確かめると（幅 1440 px）、違反は 67 件あった。63 件は文字の見え方の比（コントラスト）で、控えめな文字に使っていた `slate-500`（地との比 3.9 前後）と `slate-600`（2.3 前後）、まだ使えないフェーズを薄くした（`opacity-60`）カードの文字（3.3）。残り 4 件は、名札のない選択の欄（参照したリンクの絞り込み、要件書の下書きの選ぶ項目）。新しい本・本を消すダイアログは自作で、開いても中に閉じ込めていなかった。

## 決定

1. 幅 768 px（Tailwind の `md`）より狭いときは左の案内を隠し、上の帯に「メニューを開く」とチャットのボタンを出す。メニューは横から出る引き出し（shadcn/ui の Sheet）にし、中身は広い画面の案内と同じ部品（`ShellNav`）を使う。選ぶと閉じる
2. 文字の色は地との比を 4.5 以上にする。控えめな文字は `text-muted-foreground`（`slate-400` と同じ色）にそろえ、`slate-500`・`slate-600` は文字に使わない
3. まだ使えないものは、薄くせず点線の枠で表す
4. 名札のない入力は作らない（見える名札を `label` でつなぐか、`aria-label`）
5. ダイアログは部品（[0051](0051-design-tokens-and-shadcn-kit.md) の Dialog）を使う
6. 主な画面（本の一覧と本の中の 9 ページ）を、幅 1440 px と 375 px で axe にかけ、375 px で横にはみ出さないことを、Playwright の画面テストで確かめる。色の見え方の規則もここで見る

## 理由

- 案内を引き出しにする形は、GitLab・GitHub・AWS コンソールが狭い画面でしている形で、使う人が知っている
- 案内の中身を 1 つの部品にすると、広い画面と狭い画面で項目がずれない
- 比 4.5 は WCAG 2.2 AA（1.4.3）。この画面は長く読むもの（設計書・修正項目の説明）が多い
- 薄くすると、中の文字もいっしょに読めなくなる。点線の枠なら「まだ」が伝わり、文字は読める
- 自作のダイアログは、閉じ込め・戻る場所・読み上げを自分で作り続けることになる

## ほかの案

- 狭い画面では案内をアイコンだけにする（今の「たたむ」）：375 px ではアイコンの列でも本文が狭い
- 控えめな文字の色を新しく決める（`slate-450` のような中間）：段が増えるだけで、比 4.5 を満たす暗さには限りがある。1 つにそろえる
- 色の見え方は人の目で見る：ページが増えると見落とす

## 結果

- `web/src/components/layout/AppShell.tsx`（`ShellNav`・`PhoneBar`）、`components/ui/sheet.tsx`
- 39 ファイルの `text-slate-500`・`text-slate-600` を `text-muted-foreground` に
- 新しい本・本を消すダイアログを部品に
- テスト：`tests/entrypoints/api/test_screen_narrow_and_axe.py`。axe-core の本体は Python の開発用の依存 axe-playwright-python のものを使う（Python の CI のジョブには web/node_modules がない。[development/dependencies.md](../development/dependencies.md)）
- 設計書：[design/ui.md](../design/ui.md) 8 節、[design/components.md](../design/components.md)。使い方（manual）の 2 節と 13 節

## 出典

- WCAG 2.2「1.4.3 Contrast (Minimum)」「1.4.10 Reflow」 https://www.w3.org/TR/WCAG22/
- axe-core の規則 https://dequeuniversity.com/rules/axe/
