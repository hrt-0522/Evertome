# [#570](https://github.com/hrt-0522/Evertome/issues/570) — Codex

- ブランチ：`docs/570-web-and-mcp`
- 変更範囲：新 ADR と索引、現行の文書、担当メモ

## 2026-12-17 10:35 UTC — 着手

- 実施内容：#571 の手順を読み、#570 に担当を宣言。#571 のマージ後、作業ブランチを main の `927e896` まで早送りした。
- 判断理由：既存の手順を複製せず、過去の案と今回の決定を読み分けられるようにする。
- 検証：作業ツリーと進行中の PR に重複なし。`python3 scripts/next_adr_number.py` の結果は 0108。
- 残件の Issue：[#570](https://github.com/hrt-0522/Evertome/issues/570)
- 次の一手：Codex が新 ADR を追加し、現行文書からの参照を確認する。

## 2026-12-17 10:37 UTC — Draft PR 提出前

- 実施内容：[ADR 0108](../docs/adr/0108-web-and-mcp.md) を追加し、[入口の一覧](../docs/design/clients/README.md)、API、要件、構成と索引を更新した。
- 判断理由：利用者は Web、運用は既存 CLI、エージェントは今後 MCP と区別するため。旧案の本文を残し、旧 ADR と日付付きロードマップは変更していない。
- 検証：`python3 scripts/next_adr_number.py` で 0108 を確認。相対リンク、ADR 採番・索引、文書の鮮度、PR 規約、`git diff --cached --check` は合格。`pytest -q tests/docs` は 121 件成功、3 件は Cloud が `file://` を拒否。リポジトリのテストを変更せず、実行時に `docs/site` の読み込み先をループバック HTTP に替えると 124 件すべて成功。
- 残件の Issue：[#570](https://github.com/hrt-0522/Evertome/issues/570) の差分確認。MCP の実装は [#153](https://github.com/hrt-0522/Evertome/issues/153)。
- 次の一手：Codex が push し、Draft PR とメモを Issue に共有。依頼元が差分を確認し、ラベル付与・Ready 化と関連 Issue の整理を行う。
