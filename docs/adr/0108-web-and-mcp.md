# 0108. 利用者の入口は Web ブラウザに絞り、運用 CLI を残し、エージェントとは MCP でつなぐ

- 日付：2026-12-17
- 状態：採用（[0034](0034-one-typed-api-for-all-entrypoints.md) のうち、作る入口の範囲を変更。共通 API の決定は維持）

## 状況

当初は画面、デスクトップ、モバイル、利用者向け CLI、MCP の 5 つを計画した。すでに本づくりに使えるのは [Web 画面](../design/clients/web.md)。サーバーを起動する `evertome` などの運用コマンドは、この計画の利用者向け CLI とは用途が違う。

## 決定

- 本を作る人は Web ブラウザを使う。デスクトップとモバイルの専用アプリ、利用者向け CLI（[#152](https://github.com/hrt-0522/Evertome/issues/152)）は当面見送る。
- サーバーの運用 CLI は現在の名前と機能のまま残す。
- 外部エージェントには [MCP](../design/clients/mcp.md) を今後実装する（[#153](https://github.com/hrt-0522/Evertome/issues/153)）。Web と同じ型付きの [API](../design/api.md) を通す。

## 理由

本人が、人の操作はブラウザに集め、エージェントの操作は MCP に任せると決めた。運用には引き続きサーバーの起動や管理のためのコマンドが要る。

## ほかの案

[デスクトップ](../design/clients/desktop.md)と[モバイル](../design/clients/mobile.md)は Web 画面を Tauri で包む案だった。[利用者向け CLI](../design/clients/cli.md) は API を呼ぶコマンドを新設し、運用コマンドを改名する案だった。いずれも検討の履歴として残す。

## 結果

[入口の一覧](../design/clients/README.md)と[要件](../product/requirements.md)で、提供中の Web、今後の MCP、見送った案を区別する。[クライアントとサーバーの境界](0093-clients-folder.md)は変えない。今回の変更は文書に限り、既存機能の削除や CLI の改名、MCP の実装は行わない。

## 出典

- 2026-12-17 のプロジェクトチャットでの本人の決定、[Issue #570](https://github.com/hrt-0522/Evertome/issues/570)
