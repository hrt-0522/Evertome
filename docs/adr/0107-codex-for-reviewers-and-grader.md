# 0107. 検査・レビューの役と採点役を Codex（ChatGPT Pro のサブスクリプション）で動かし、書く役は Claude のままにする

- 日付：2026-12-17
- 状態：採用（まだコードはない。[0095](0095-experiments-on-subscription-token.md) の「他社のモデルに入るときに資格を決め直す」を、検査・レビューの役と採点役について決めた。[0096](0096-per-book-model-lineups-for-experiments.md) の「検査役・採点役は替えない」を、この移し方に限って改める）

## 状況

今は全部の役が Claude（Agent SDK、サブスクリプションの長期トークン）で動いている（[0009](0009-personal-use-subscription.md)・[0095](0095-experiments-on-subscription-token.md)）。本人は ChatGPT Pro も契約していて、Claude に頼りすぎずに混ぜたいと考えた（2026-12-17）。設計やレビューは Codex、執筆は Claude のように、役ごとにどちらでも選べるアダプターの形にしたい。

同じ日に、本人は「独自のハーネスはまだ作れない」「Evertome はプロダクトが重心で、学ぶ場ではない」とも言った（[ロードマップ 2026-12-17](../product/roadmap/2026-12-17.md)）。

今の作りで分かっていること（2026-12-17 にコードで確かめた）：

- 役の型（`workflow/model/roles.py` の `Role`）は Claude Code の形をしている。道具の名前（Read・Glob・Grep・Write・Edit・WebFetch・WebSearch・Bash）、権限の方式（`dontAsk`）、`setting_sources`、閉じ込めの設定（Claude Code の settings の形）、費用の上限（`max_budget_usd`）
- エンジンとの約束（`AgentExecutor`）は提供元を知らない。Claude に縛られているのは `generation/adapters/claude/` の実行器（`ClaudeAgentOptions` を作る、守るファイルを PreToolUse のフックで止める、利用枠とログインの状態を `RateLimited` にする、トレースの提供元を Anthropic に決め打ちする）
- 守るファイルの前後の比較（`file_stamps`）と、構造化した出力を受け取る関数は、提供元によらない
- 検査・レビューの役は、読む道具（と Web）と構造化した出力だけを持ち、書く道具を持たない。書く役（執筆・直し手・仕上げ）とコードの検証役は、書き込みと Bash と閉じ込めに頼る
- 評価の基盤は、LLM に聞く口（`evaluation/domain/ports.py` の `Judge`）だけを持ち、Claude につなぐのは `entrypoints/evaluating.py` の `ClaudeJudge` だけ。採点の答えの形はすでに全項目が必須で、余分な項目を許さない

OpenAI の文書で分かったこと（2026-12-16 に確かめた）：

- Codex は ChatGPT のログインで `codex exec`（JSON の出来事の列、`--output-schema`、読むだけ・作業場所だけ書けるのサンドボックス）と Codex SDK（Python は app-server を JSON-RPC で動かす）から動かせる。app-server はログインの種類（API キー・ChatGPT・デバイスコード）と、利用枠を読む口を持つ
- 一方で OpenAI は、自動化の認証は API キーを勧めている（CI 向けの文書「The right way to authenticate automation is with an API key」）。ChatGPT のログインでの自動化について、同じ `auth.json` を同時に動く仕事や複数の機械で使わない、公開のリポジトリで使わない、と書いている。app-server の認証は商用・ホストしたサービスには許されていない
- 個人向けの利用規約は、資格を他人と共有すること、利用枠の上限を避けることを禁じている
- ChatGPT と Codex は同じ利用枠を使う

本人の判断（2026-12-17）：自分の Mac で自分だけが使う自動化は許されている範囲として進める。

## 決定

- 役ごとに、提供元（Claude か Codex）とモデルを選べるようにする。`AgentExecutor` の約束は変えず、役の提供元で Claude の実行器と Codex の実行器に振り分ける。Codex の実行器は `generation/adapters/codex/`、Codex の採点役は評価の基盤の adapters に置く（[0091](0091-platforms-first-layers-inside.md)）
- Codex で動かす役（本人の採用、2026-12-17）：
  - 計画レビュー（`plan_reviewer`）
  - 内容の検査（`content_reviewer`。修正の内容の検査も同じ役の名前）
  - 出典の検査（`citation_reviewer`。修正の出典の検査も同じ）
  - 部と全体の一貫性レビュー（`consistency_reviewer`）
  - 評価の LLM の採点役（`external_grader`）。採点役は Codex 1 つだけにし、Opus と 2 人で採点しない
- Claude のままにする役：要件定義（`requirements`）、チャット欄（`chat`）、調査（`research`）、計画（`planner`）、執筆（`writer`）、仕上げ（`finisher`）
- あとで決める役：図のレビュー（`figure_reviewer`）、修正の振り分け（`revision_judge`）、コードの検証（`code_verifier`）
- 資格：Codex は本人の ChatGPT Pro に、ChatGPT のログイン（デバイスコードか画面のログイン）で入る。API キーは使わない。ログインの情報はアプリ専用の置き場（`CODEX_HOME`）に置き、OS やターミナルの codex のログインと分ける（[0031](0031-separate-app-login.md) と同じ考え方）。同じログインの情報を同時に読み書きしないよう、Codex の呼び出しは 1 つの常駐のプロセスにまとめる
- 利用枠：Codex の上限に当たったら、戻る時刻まで待つ（[0003](0003-quality-first-no-model-downgrade.md)）。本の途中で Claude に替えて続けない。関門の厳しさが本の途中で変わるため
- 本のモデルの組み合わせは、本を作るときに決めて替えない（[0096](0096-per-book-model-lineups-for-experiments.md)）。作っている途中の本は、Claude の検査役のまま最後まで動かす
- 採点役のバージョンの指紋に、モデルの名前に加えて推論の強さを入れる。指紋が変わった前後の点は比べない。点の推移は採点役のバージョンで線を分ける
- 移す順番：採点役を先に、分野の設定（#133）で物差しが変わるのと同じときに替える（比べられなくなる切れ目を 1 回にする）。検査役は実験の本で 1 つずつ替え、今の検査役と並べて確かめてから本番の組み合わせに入れる（[ロードマップ 2026-12-17](../product/roadmap/2026-12-17.md) 4・5 節）

## 理由

- 書き手と検査役を別のモデルにすると、書き手から独立して検査するという [0005](0005-separate-writer-and-reviewer-processes.md) の考え方に、モデルの独立も加わる。今は Opus が書いて Opus が検査し、Opus が採点していて、同じモデルをひいきする恐れがある（[0096](0096-per-book-model-lineups-for-experiments.md) の結果）
- 検査・レビューの役は読む道具と構造化した出力だけなので、Codex の読むだけのサンドボックスと出力の形の指定で置き換えやすい。守るファイルは、フックの代わりに OS のサンドボックスで書けなくなる（フックより強い）。前後の比較はそのまま使える
- Codex SDK は OpenAI の純正のハーネスなので、独自のハーネス（ロードマップ 12-08 の段階 07）を作らずに済む。要るのは役の型のうち、読むだけの役の部分を Claude から切り離すことだけ
- 書く役を Claude のままにするのは、本の品質そのものだから（[0003](0003-quality-first-no-model-downgrade.md)）。Codex で同じ以上と示せていない
- 2 つのサブスクリプションの利用枠に分かれるので、Claude の利用枠待ちが減る
- 採点役を 2 人にしないのは本人の判断（利用枠を無駄に使う）

## ほかの案

- 全部の役を Claude のまま：今の形。同じモデルが書き・検査し・採点する偏りが残る
- 採点役を Opus と Codex の 2 人にする：偏りを測れるが、利用枠を倍使う。本人が選ばなかった
- Codex を API キーで動かす：OpenAI が自動化に勧める形だが、漏れたときの課金の上限がなく、[0095](0095-experiments-on-subscription-token.md) で API キーをやめた理由と同じで選ばない
- 計画（設計）も Codex にする：計画は本の骨組みを決める書く役（[0096](0096-per-book-model-lineups-for-experiments.md) の書く役）で、検査役より影響が大きい。今は Claude のまま

## 結果

- 検査役と採点役がどちらも Codex になるので、Codex の好みに合わせて直した本を Codex が採点する。比べるときの点は Codex の検査役に有利に出る。だから検査役を移す判断は、点だけでなく、人の抜き取り（数章を読み、指摘の当たり外れを見る）で行う（[design/evaluation.md](../design/evaluation.md) の「採点役の確かめ」）
- 1 周目の合格率は検査の厳しさの指標で、本の品質の指標ではない。移す前と後で比べるときに取り違えない
- 採点役を替えた前の点（Opus）と後の点（Codex）は比べない。公開中の本と実験の本を Codex で一度採点し直して基準にする
- 利用枠の上限に当たったときの採点は、今は章の全項目を人の確認として残してしまう。Codex に替える PR で、打ち切って記録を残さず、戻る時刻を見せる形に直す
- OpenAI の厳密な出力の形は全項目が必須なので、検査役の答えの形（既定値のある項目）を変換して渡す
- 出典の検査は資料のページを開く。Codex で同じことができるかを確かめてから移す（いちばん最後）
- Pro の週の上限に当たると数日待つことがある。画面で Codex の利用枠を見えるようにする
- 他の人に使わせる段になったら、Codex も Claude と同じく、使う人それぞれの資格に替える（[0095](0095-experiments-on-subscription-token.md) の見直す条件と同じ）。そのときこの決定を見直す
- [product/constraints.md](../product/constraints.md) の C-03 を同じ PR で直した。[design/models.md](../design/models.md) の役の表は、コードを替える PR で直す

## 出典

- 2026-12-17 の本人の決定（「レビュー系のやつは Codex にやってもらう、これ採用で」「2 人目の採点役はいらない」「独自ハーネスはまだ作れない」「プロダクトだよ」、ChatGPT は Pro）
- [Codex：Non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)
- [Codex：CI/CD での認証](https://learn.chatgpt.com/docs/auth/ci-cd-auth.md)
- [Codex：App Server](https://learn.chatgpt.com/docs/app-server.md)
- [Codex SDK](https://learn.chatgpt.com/docs/codex-sdk.md)
- [ChatGPT と Codex の利用枠（OpenAI ヘルプ）](https://help.openai.com/en/articles/20001625-understanding-chatgpt-and-codex-shared-usage-limits)
- [OpenAI Terms of Use](https://openai.com/policies/terms-of-use/)
