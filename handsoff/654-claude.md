# Issue 654 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/654
- ブランチ：`feat/654-lab-structures`
- 変更範囲：site/lab_policy.py・lab-worker.js・PIN・掲載コードの指示。Reading Room 側は hrt-0522/reading-room#29

## 2026-12-28 UTC — 使える書き方を広げる

- 実施内容：クラス・集合・例外・collections・heapq・bisect・random、ADR 0119
- 検証：先に落ちるテストを書いてから実装。連結リスト・スタック・幅優先・ヒープ・二分探索木の 5 例を、
  本物の Pyodide 0.27.7（npm の配布物。指紋は一致）の Worker で動かし、出力を確かめた。
  numpy・matplotlib の入った Worker は、この環境では取得できず動かしていない（Mac で確かめる）
- 残件の Issue：なし
- 次の一手：Reading Room の指紋を先に広げ、マージ後に Mac で本を作る
