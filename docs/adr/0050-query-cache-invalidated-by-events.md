# 0050. 画面の控えは変化の知らせで読み直し、時間では古くしない

- 日付：2026-12-12
- 状態：採用（#352）

## 状況

[0049](0049-standard-web-foundation-libraries.md) で、画面のデータの取得と控えを TanStack Query＋openapi-fetch に任せると決めた。実際に置き換えるとき、次の 3 つを決める必要があった。

- 控えをいつ古くするか。TanStack Query は既定では、画面に戻ったときや時間が経ったときに読み直す。一方サーバーはもう、資源が変わったら `/api/v1/events` で知らせる（[design/api.md](../design/api.md)、#150）
- 知らせから「どの控えを読み直すか」をどこに書くか。今までは各ページが `useReloadOn` で自分の知らせを選んでいた。同じ資源を 2 つのページが読むと、片方だけ読み直す抜けが出る（修正の一覧をチャットから変えたとき、窓のイベントで別に知らせていた）
- 呼び出し方。0049 では openapi-fetch と TanStack Query のつなぎに openapi-react-query を挙げた

## 決定

1. 控えは時間では古くしない（`staleTime` は無限、画面に戻っても読み直さない）。変化の知らせが来たら、その資源の控えだけ読み直す。つなぎ直しでサーバーが覚えていない範囲になったら（resync）、全部を読み直す
2. 知らせの種類から読み直す控えへの対応は、`web/src/api/queries.ts` の表 1 つだけに書く。控えの鍵は資源の階層にそろえる（本の中の資源は `["book", 本, 資源]`）。ページは読み直しを書かない。続けて来た知らせは 300 ミリ秒まとめ、同じ控えは 1 回だけ読み直す
3. 操作の答えがその資源の新しい形なら、控えに入れる（読み直さない）。ほかの資源に響くなら、その控えを読み直させる
4. 例外を 2 つ置く。実行 1 つのスパンは追記だけの流れなので、前回の位置から先だけを読む自作のまま（`useRunData`）。LLM の採点は終わりの知らせがないので、動いているあいだだけ 3 秒おきに読む
5. 呼び出しは openapi-fetch を `api/client.ts` の操作ごとの関数で包み、TanStack Query にはその関数を渡す。openapi-react-query は使わない
6. 画面の場所（#353）は、0049 の「ファイルで場所を決める形」ではなく、コードでルートの木を書く形（`web/src/routes.tsx`）にした

## 理由

- サーバーが変化を知らせるので、時間で古くすると、変わっていないものを読み直すだけになる。逆に知らせで読み直せば、ほかの画面・ほかの機械での変更もすぐ映る
- 対応を 1 つの表にすると、同じ資源を読むページがいくつあっても、読み直しの抜けが起きない。表はテストで確かめられる（`queries.test.ts`）
- ループが書いている間は、同じファイルの知らせが続けて来る。まとめないと、同じ資源を何度も読みにいく
- スパンは数千件になり、毎回全部を読み直すと重い。追記の位置で続きを読むのは API の作り（cursor）どおり
- 操作ごとの関数で包むと、区切って読む一覧をまとめて読む・答えを画面の形にそろえる、を 1 か所に書ける。openapi-react-query は道ごとに直接 GET を書く形で、この包みと重なる。依存を 1 つ減らせる
- ルートが 15 ほどで、ファイルで決める形にするとビルドの道具（ルートの木を作るプラグイン）が増える。コードで書いても、リンクの値と URL の値には同じく型が付く

## ほかの案

- 時間で古くする（例：30 秒）＋知らせ：知らせがあるので、時間の読み直しは無駄が増えるだけ
- ページごとに知らせを選ぶ（今までの `useReloadOn`）：読み直しの抜けが起きた
- openapi-react-query：上の理由で使わない。操作が増えて包みが重荷になったら見直す
- スパンも TanStack Query の無限の一覧にする：知らせのたびに読んだページを全部読み直すので、数千件の実行で重い

## 結果

- `web/src/api/`：`http.ts`（openapi-fetch・Problem Details・401 でセッションを作り直す）、`client.ts`（操作ごとの関数）、`models.ts`（型の名前だけ）、`queries.ts`（鍵・知らせの表・まとめ）、`hooks.ts`（読む資源ごとの hook）。手書きの `types.ts` と `useReloadOn` はなくした
- 答えの型で、既定値のある項目も必須にした（#366）。画面の型に「ないかもしれない」が混ざらない
- 知らせのない資源を足すときは、サーバーの知らせの種類と、この表を同じ PR で足す

## 出典

- TanStack Query「Important Defaults」「Query Invalidation」 https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults
- openapi-fetch https://openapi-ts.dev/openapi-fetch/
- TanStack Router「Code-Based Routing」 https://tanstack.com/router/latest/docs/framework/react/routing/code-based-routing
