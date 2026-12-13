# 0082. 記録に文で残すものは、code と値も一緒に残す

- 日付：2026-12-12
- 状態：採用（#466・#394）

## 状況

[0078](0078-server-words-by-id-translated-on-screen.md)・[0081](0081-sentences-built-by-their-owner-in-each-language.md) のあとも、英語の画面に日本語が残った。ファイルに**文として**残る記録だった。

- 修正項目の履歴（`revisions.json` の `history[].event`・`note`：「あなたが足した」「2 回目の試行」）
- 実行の待つわけ（`run.json` の `wait_reason`：エンジンの `WaitDecision.reason`）
- ループの知らせ（`control.json` の `message`：「計画が終わったので、実行を始めました」）

文だけが残っているので、読むときに言語を変えられない。

## 決定

1. **これからの記録は、日本語の文と一緒に code と値も残す**。文は今までどおり残す（CLI・MCP・前の画面が読む）
   - 履歴：`HistoryEntry.event_code`・`event_values`（added＋source、状態の名前、rewrite）、決まった文のメモだけ `note_code`・`note_values`（attempt・judged_accepted・judged_declined・check_gone・interrupted）
   - 待つわけ：`WaitDecision.code`・`values`（quota_reset・quota_unknown・blocked・retry_after・too_many_waits・too_far）→ `RunRecord.wait_code`・`wait_values`
   - 知らせ：見回りの `said(code, **values)` が文と code と値を作る。フェーズの値はグラフの ID
2. **前の記録（文だけ）**：履歴の出来事は決まった文なので、読むときに文から code に読み替える（`event_code_of`）。待つわけと知らせは読み替えず、文のまま出す
3. 画面は code の言い方に値を差し込む（`web/src/i18n/vocab.ts`）。日本語の画面は、細かい理由が入っている記録の文をそのまま出す（待つわけ）か、同じ言い方を辞書から出す
4. 人や役が書いたメモ（直す役の報告、人が書いた頼み方、振り分けの理由そのもの）は中身なので訳さない
5. まだ文だけのもの（ノードの結果のメモ・章のメモ・仕事の報告・ログインの文）は #470 で同じ形にする

## 理由

- 文と code を両方残すと、読む側を壊さずに移れる。code だけにすると、前の画面と CLI が読めなくなる
- 決まった文から code への読み替えは、文の型が少なく変わらない履歴の出来事にだけ使う。値の入った文（待つわけ）を正規表現で読むのは壊れやすい
- フェーズの値を日本語の名前でなく ID で残すと、画面がグラフの名前の辞書（0078）で引ける

## ほかの案

- 記録には code だけを残し、文は読むときに作る：前の記録・CLI・MCP を同時に直すことになる
- 読むときに文を翻訳する（機械翻訳）：決まった文には大げさで、結果も揺れる

## 結果

- 記録に決まった文を足すときは、code と値も残し、画面の辞書（`vocab`）に日本語と英語を足す
- 設計書は [design/ui.md](../design/ui.md) 5 節、[design/api.md](../design/api.md)
