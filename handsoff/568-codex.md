# [#568](https://github.com/hrt-0522/Evertome/issues/568) — Codex

- ブランチ：`docs/568-agent-handoff`（GitHub の main `648042b` から作成）
- 変更範囲：ルートの AGENTS.md・CLAUDE.md と handsoff/ のみ

## 2026-12-17 10:31 UTC — Draft PR 提出前

- 実施内容：Evertome Cloud で重複がないことを確認し、Issue に担当を宣言。両者の入口、[共有手順](README.md)、[テンプレート](TEMPLATE.md)とこの記入例を追加した。
- 判断理由：担当別の追記で同時編集の衝突を減らし、Issue にコミット固定リンクを残して別ブランチからも参照できるようにした。
- 検証：新規5ファイルの相対リンク11件、`git diff --cached --check`、文書の鮮度とPR規約の検査関数は合格。`pytest -q tests/docs` は121件成功、3件はCloudのブラウザーが `file://` を拒否。実行時のみ `docs/site` をループバックHTTPで配信し、読み込み先を替えて再実行すると124件すべて成功。
- 残件の Issue：[#568](https://github.com/hrt-0522/Evertome/issues/568) の差分確認とマージ。
- 次の一手：Codex が push 後に Issue へメモと Draft PR を共有する。依頼元が差分を確認し、ラベルを付けて Ready にする。
