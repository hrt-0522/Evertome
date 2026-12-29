# Issue 750 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/750
- ブランチ：`fix/750-chapter-command-records`
- 変更範囲：`site/listing_versions.py`、`checks.py`、テスト、ADR 0131、`docs/design/phases/execution.md`

## 2026-12-29 UTC — 章コマンドは掲載コードの記録を変えない

- 実施内容：`listing_versions.verify` に `save` を足し、正式な検査のときだけ記録を書く・消す
- 判断理由：図の実測（`write/measurements/`）と同じ決まりにそろえた。守る範囲から外すと、エージェントが
  検査の証拠を書き換えられるので、とらなかった
- 検証：章コマンドと同じ呼び方で `write/` が変わらないテストが、直す前に落ちるのを確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映し、直せなかった項目をもう一度直させる
