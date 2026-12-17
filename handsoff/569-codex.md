# [#569](https://github.com/hrt-0522/Evertome/issues/569) — Codex

- ブランチ：`fix/569-create-reading-room-environments`（GitHub の main `4d9882f` から作成）
- 変更範囲：Reading Room の環境ファイル作成処理・回帰テスト・この担当メモ。実際の公開と環境設定変更は対象外

## 2026-12-17 10:47 UTC — Draft PR 提出前

- 実施内容：環境ファイルがない初回公開では sha なしで作成するようにした。作成 PUT の 422 後は再取得し、ファイルが見つかった場合だけ競合更新として再試行し、404 のままなら元の PUT の状態・メッセージを保った失敗にした。初回作成、既存更新、競合作成、非競合 422、権限エラーを回帰テストにした。
- 判断理由：GitHub の 422 は競合だけでなく入力エラーにも使われるため、ファイルの存在を確認せず一律に再試行すると本来の失敗を隠す。別処理による作成を確認できた場合にだけ競合として扱う。
- 検証：公開アダプタ 26 件、関連 Python 80 件、ruff check・format、import-linter、pyright、文書鮮度の単体検査 8 件が成功。Web は check 308 件と build が成功し、ビルド前に全体検査で失敗していた favicon 3 件も build 後に成功。重い全体検査は依頼どおり GitHub CI に任せる。
- 残件の Issue：[#569](https://github.com/hrt-0522/Evertome/issues/569) の差分確認。
- 次の一手：Codex が commit・push して Draft PR とこのメモのコミット固定リンクを Issue に共有する。依頼元が確認後にラベル付与と Ready 化を行う。
