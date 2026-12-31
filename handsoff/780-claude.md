# Issue 780 — Claude

- Issue：https://github.com/hrt-0522/evertome/issues/780
- ブランチ：`fix/780-no-figure-question`
- 変更範囲：`phases/requirements/prompts.py`、`docs/design/phases/requirements.md`

## 2026-12-31 UTC — 要件定義で見せ方を聞かない

- 実施内容：形式の説明から「図の多さ、コードを動かすか」を外し、見せ方を聞かない・おまかせの答えに書かない決まりを足した
- 判断理由：先に量や種類が決まると、計画役が説明ごとに考える余地がなくなる。著者の希望は言葉のまま残す
- 検証：指示の文をテストで確かめた。実際の聞き方は、次に本を作るときに見る
- 残件の Issue：なし
- 次の一手：なし
