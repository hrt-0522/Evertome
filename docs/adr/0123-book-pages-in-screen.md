# 0123. 画面の中の本のページは同じ送り元で動かし、できることを CSP で絞る

- 日付　2026-12-28
- 状態　採用（[#667](https://github.com/hrt-0522/Evertome/issues/667)。[0056](0056-chapters-api-and-pages.md) の決定 4 の枠の設定を上書きする）

## 背景

[0056](0056-chapters-api-and-pages.md) は、原稿のタブの枠に `sandbox="allow-scripts allow-popups"` を付け、本のページが画面に触れないようにした。
動く図・数直線・掲載コードが増えて、2 つの困りごとが出た。

- 枠の中は素性のない送り元になる。ログインのクッキー（SameSite=Strict）が付かず、CSS と JS が 401 で止まる。仮に読めても、素性のない送り元からは Worker を作れず、コードは動かない
- 掲載コードの Worker は `/lab-v1/` の実行環境を読む（[0116](0116-listing-runtime.md)）。Reading Room は配っているが、画面のサーバーにはなかった

一方で、「新しいタブで開く」は枠も制限もなく、本のページが画面と同じ送り元で動いていた。

## 決定

1. 枠に `allow-same-origin` を足す。守りは枠でなく、サーバーが本のファイルに付ける CSP で行う。新しいタブで開いたときにも同じ守りが効く
2. 本のページが動かせるスクリプトと Worker は、その本の `site/assets/`（道具が組み立てるところ）だけ。インラインのスクリプトとほかの場所の JS は動かない。`connect-src 'none'` で、画面の API への通信も止める。フォームの送信と、よそのサイトの枠に入ることも止める
3. JS のファイルには Worker のための CSP を付ける（Worker の決まりは、その JS の応答のヘッダーで決まる）。通信先は `/lab-v1/` だけ
4. `/lab-v1/` を画面のサーバーが配る。配るのは `lab-runtime.json` の一覧にある名前だけで、毎回指紋を確かめる。検査と同じキャッシュを使い、なければ固定した入手元から取る。読むには、本のページと同じログインが要る

## ほかの案

- 枠はそのままにして CSS と JS をログインなしで配る：Worker が作れないので、コードは動かないまま。本の中身の一部もログインなしで読める
- 本のページを別のポートで配る：送り元を完全に分けられるが、ログインと、外から開いたとき（Tailscale など）の名前がもう 1 組要る。本のページが動かすのは道具のスクリプトだけなので、今は見合わない。エージェントに JavaScript を書かせるようになったら、この案に変える

## 結果

- 画面の枠・新しいタブ・Reading Room で、図とコードが同じように動く
- `allow-scripts` と `allow-same-origin` を両方付けると、枠の中のスクリプトは枠の制限を外せる。だから、`assets/` に道具以外の JS が入らないことが守りの前提になる
- `entrypoints/api/book_pages.py`、`generation/adapters/rendering/lab_runtime.py`、`tests/entrypoints/api/test_book_site.py`

## 出典

- HTML Living Standard「The iframe element」（allow-scripts と allow-same-origin の注意） https://html.spec.whatwg.org/multipage/iframe-embed-object.html#attr-iframe-sandbox
- W3C「Content Security Policy Level 3」（パスでの照合、Worker の決まり） https://www.w3.org/TR/CSP3/
