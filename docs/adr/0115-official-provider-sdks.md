# 0115. Codex と Claude の通信は公式 SDK に任せる

- 日付：2026-12-21
- 状態：採用（[0107](0107-codex-for-reviewers-and-grader.md)・[0109](0109-experiment-models.md) の接続方法を補足）

## 状況

専用ログインに成功しても、独自の中継処理と Unix ソケットの通信方式が合わず、Codex の初期化が止まった。Claude の候補取得にも独自の HTTP 処理が残っていた。

## 決定

Codex は OpenAI 公式の openai-codex の AsyncCodexClient で認証の種類、候補、スレッド、ターン、通知、使用量、中断と終了を扱う。専用領域の排他は SDK の起動から終了まで保つ。Claude は生成に Claude Agent SDK、モデル一覧に Anthropic Python SDK を使う。両者ともアプリ専用のログインだけを使う。

## 理由

SDK が通信方式と実行環境の組み合わせを管理する。スレッド開始時に実際のモデルと権限を照合でき、Claude の正確な ID と作成日時もページをまたいで取得できる。

## ほかの案

独自の中継処理を直す案や、SDK 失敗時に CLI や直接の HTTP 通信に戻す案は、通信の実装を二重に持つので採らない。

## 結果

[旧常駐サーバーの停止](../development/codex-experiments.md)が必要になる。役の割り当て、保存済みの選択、利用枠の待機、資料を限定した本で Codex を使わない制約は変えない。認証済みの一覧を取得できない場合は、取得できなかった提供元を知らせる。

## 出典

- [Issue #624](https://github.com/hrt-0522/Evertome/issues/624) と本人の指示（通信は両方とも公式 SDK を使う）
- [OpenAI Codex SDK](https://learn.chatgpt.com/docs/codex-sdk)・[Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/python)・[Anthropic Python SDK](https://github.com/anthropics/anthropic-sdk-python)
