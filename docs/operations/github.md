# GitHub の設定

この文書は、道具のリポジトリ（hrt-0522/textbook-creator）の GitHub 側の設定のうち、コードで持っているものと当て方を表す。なぜそうしたかは [ADR 0067](../adr/0067-protect-main-with-ruleset.md)。

## main を守るルールセット

中身は `infra/github/main-ruleset.json`。ダッシュボードでは変えず、ファイルを PR で直してから当てる。プランは GitHub Pro（無料のプランの非公開リポジトリではルールセットを使えない）。

| 決まり | 中身 |
| --- | --- |
| 対象 | 既定のブランチ（main）。誰も素通りできない |
| 消す・書き換える | 禁止（force push もできない）。履歴は一本 |
| マージ | PR を通した squash だけ |
| 必須の検査 | 「CI（重い検査まで通った）」。CI の `full-ci-status` のジョブが、重いジョブまで全部通ったときだけ PR の先頭の commit に出す。GitHub Actions の App が出したものだけを数え、main に追いついた commit でなければならない |

### 当てる

初めて（ルールセットがまだないとき）：

```bash
gh api repos/hrt-0522/textbook-creator/rulesets --input infra/github/main-ruleset.json
```

直したあと（ID は `gh api repos/hrt-0522/textbook-creator/rulesets --jq '.[] | "\(.id) \(.name)"'` で調べる）：

```bash
gh api -X PUT repos/hrt-0522/textbook-creator/rulesets/<ID> --input infra/github/main-ruleset.json
```

当てたら、ラベル付きの PR が列でマージされるのを 1 本見て確かめる。

### 困ったとき

| こんなとき | すること |
| --- | --- |
| 列が「マージできませんでした」とラベルを外した | PR の先頭の commit に「CI（重い検査まで通った）」の印があるか見る。ない（重いジョブのどれかが落ちた・飛んだ）なら、直して push し、ラベルを付け直す |
| 急いで main を直したい | ルールセットは誰も素通りできない。PR を作り、列で通す |
| ルールセットを止めたい | `enforcement` を `disabled` にして当て直す（消さない） |
