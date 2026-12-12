# 0077. クラスをつなぐ関数 cn の中身を、clsx＋tailwind-merge から npm の cn に替える

- 日付：2026-12-12
- 状態：採用（#459）

## 状況

画面の部品は、クラスをつなぐ関数 `cn`（`web/src/lib/cn.ts`）を使う。中身は clsx（条件付きでつなぐ）と tailwind-merge（同じ役の Tailwind のクラスは後のものを残す）で、shadcn/ui のもとの決まりの形だった（[0051](0051-design-tokens-and-shadcn-kit.md)）。

#400 で shadcn の CLI を使える形にしようとしたところ、今の CLI（4.24.1）は部品を `import { cn } from "cn"` の形で出し、npm の `cn` を依存に足すことがわかった。`components.json` の `aliases.utils` を何にしても同じだった（CLI のコードで確かめた）。上流は、移る道具 `npx shadcn migrate cn` も出している。clsx＋tailwind-merge のままだと、CLI で部品を入れるたびに import を手で書き換えることになり、#400 の「手の置き換えをやめる」が果たせない。

## 決定

1. `cn` の中身を npm の `cn`（https://github.com/shadcn-ui/cn 、MIT、作者は shadcn/ui の shadcn と aidenybai）にする。依存から clsx と tailwind-merge を外す
2. `web/src/lib/cn.ts` は `export { cn, type ClassValue } from "cn"` だけにする（`npx shadcn migrate cn` が作る形と同じ）。今の部品はここから読み続け、CLI で入れ直す部品は `"cn"` から直に読む（#400）
3. 振る舞いは `web/src/lib/cn.test.ts` で押さえる：同じ役のクラスは後が勝つ、うちの色の名前（`text-muted-foreground` など）と文字の大きさ（`text-sm`）は両方残る、状態つきのクラスは同じ状態どうしで比べる、条件・配列・オブジェクトを受け取る。このテストは移る前の clsx＋tailwind-merge でも通ることを確かめた

## 理由

- shadcn/ui の部品は CLI の出す形のまま持つ方が、上流の直し（アクセシビリティなど）を `add --diff` で見て取り込める。関数だけ別の形にすると、その差が毎回出る
- `cn` は clsx と tailwind-merge と同じ使い方で、置き換えは 1 行で済む。依存が 2 つから 1 つになり、`cn` 自体はほかの部品に頼らない（間接の依存がない）。入れるときに動く仕掛け（install のスクリプト）もない
- うちが気にする「色の名前と文字の大きさを取り違えない」は、テストで押さえたので、上流が変わっても気づける

## ほかの案

- clsx＋tailwind-merge を残し、CLI が出した部品の import を毎回手で直す：#400 の目的に反する。直し忘れても型の検査では気づけない（`cn` の npm の部品が入っていれば、そのまま動いてしまう）
- CLI の出力をあとで書き換える仕掛けを作る：上流の形とずれ続け、仕掛けの手入れが増える

## 結果

- 依存：`cn` を足し、`clsx`・`tailwind-merge` を外した（[development/dependencies.md](../development/dependencies.md)）
- `cn` はまだ 0.5 で若い。うちの使い方で結果が変わったら `cn.test.ts` が落ちる。戻すときは `lib/cn.ts` を前の 3 行（`twMerge(clsx(inputs))`）に戻し、依存を戻すだけでよい
- 設計書は [design/components.md](../design/components.md)

## 出典

- shadcn-ui/cn https://github.com/shadcn-ui/cn
- shadcn/ui「CLI」 https://ui.shadcn.com/docs/cli
- tailwind-merge https://github.com/dcastil/tailwind-merge
