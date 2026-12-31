# Issue 771 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/771
- ブランチ：`fix/771-wait-for-network`
- 変更範囲：`workflow/runtime/`、`adapters/claude/session.py`・`executor.py`、`source_runtime.py`、画面の待つ理由、文書

## 2026-12-31 UTC — ネットにつながるまで、試行に数えずに待つ

- 実施内容：つながらなかった結果を見分け、利用枠の上限と同じ「待ち」にする。1 分ごとに確かめ直す
- 判断理由：眠っている Mac は数秒だけ起きるので、回数で打ち切ると使い切る。応答が長すぎるなどのエラーも同じ
  「API Error:」で始まり番号がないので、つながらないことを示す言葉があるときだけ待つ
- 検証：実際の記録の結果の形をそのままテストに使い、直す前に落ちるのを確かめた
- 残件の Issue：なし
- 次の一手：Mac に反映する
