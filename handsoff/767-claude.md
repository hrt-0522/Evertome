# Issue 767 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/767
- ブランチ：`docs/767-book-versioning-roadmap`
- 変更範囲：`docs/product/roadmap/`。コードとほかの文書は対象外

## 2026-12-29 UTC — 本専用のバージョン管理の構想をロードマップに載せる

- 実施内容：`docs/product/roadmap/2026-12-29-book-versioning.md` を足し、一覧に載せた。構想の Issue #762〜#766 を起票した
- 判断理由：ロードマップは書き換えない決まりなので、新しい日付のファイルにした。今は作らないので、順番の正本は 12-17 版のまま。
  本人が決めたことと、まだ決めていない案を分けて書いた
- 検証：`uv run pytest -q tests/docs`
- 残件の Issue：#766（親）、#762・#763・#764・#765
- 次の一手：なし。始めるかは本人が決める
