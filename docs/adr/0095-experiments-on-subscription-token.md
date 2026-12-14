# 0095. 実験も API キーを使わず、サブスクリプションの長期トークンで動かす

- 日付：2026-12-14
- 状態：採用（[0040](0040-separate-experiments-with-api-key.md) の「実験は API キーで動かす」を置き換える。本番と実験を分けることは 0040 のまま）

## 状況

[0040](0040-separate-experiments-with-api-key.md) では、本番の本と実験を分け、実験だけは提供元ごとの API キー（使った分だけ払う）で動かすと決めた。課金が分かれて実験の費用を測れること、本番の利用枠を食わないこと、規約に沿って自前のハーネスや他社のモデルを動かせることが理由だった。

2026-12-14 に本人が見直した。API キーは、漏れたときに上限なく課金されるおそれがあり、置き場所と回し方の手間も増える。一方、今のエージェントは `claude setup-token` で作ったサブスクリプションの長期トークンで動いていて、アプリ専用の設定フォルダ（`CLAUDE_CONFIG_DIR`）に置くので、OS やターミナルの claude のログインとは分かれている（[0031](0031-separate-app-login.md)）。今は他の人に使わせる段ではなく、使うのは本人だけ。

規約（[Claude Code：Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)、2026-12-14 に確認）の線は次のとおり。

- サブスクリプションのログイン（OAuth）は、契約した本人が Claude Code と Anthropic の純正のアプリを「ふつうに使う」ためのもの。Pro・Max の利用枠も、Claude Code と Agent SDK の個人のふつうの使い方を前提にしている。
- 製品やサービスを作って他の人に使わせる開発者は、Agent SDK を使うものも含めて API キーを使う。他人のサブスクリプションの資格で要求を流したり、他人のログインやトークンを集めて預かったりしてはいけない。

## 決定

- 実験も、本番と同じサブスクリプションの長期トークン（アプリ専用の設定フォルダ、[0031](0031-separate-app-login.md)）で動かす。API キーは使わない。
- 本番と実験を分けること（実験は実験用の本だけで行う・実験の結果で本番を変えるのは評価で同じ以上と示せて本人が採用したときだけ）は [0040](0040-separate-experiments-with-api-key.md) のまま。
- このトークンで動かせるのは、Claude Code と Agent SDK を通す実験だけ。自前のハーネスから Messages API を直接呼ぶ実験と、他社のモデルを使う実験は、このトークンでは動かせない。その段（[ロードマップ](../product/roadmap/2026-12-08.md) 4.1 節の段階 8〜13 の一部）に入るときに、資格の持ち方をもう一度決める。

## 見直す条件

- 他の人に使わせる段になったとき。そのときは、使う人がそれぞれ自分の資格（自分の API キーか、自分のサブスクリプションで純正の手順でログイン）で入る形にし、アプリが他人のトークンを預からない（[0031](0031-separate-app-login.md) の結果と同じ）。
- 上に書いた、Claude Code と Agent SDK を通さない実験に入るとき。
- 実験が本番の利用枠を食って、本番の本が利用枠待ちで止まるようになったとき。

## 理由

- 漏れたときに上限なく課金される資格を持たずに済む。置き場所と回し方の仕組みも増えない。
- 今は本人だけが、自分の契約で、純正の Agent SDK を通して使うので、規約の「個人のふつうの使い方」の範囲に収まる。
- 本番と実験の分け方は資格と関係なく保てる（本を分ければよい）。

## ほかの案

- [0040](0040-separate-experiments-with-api-key.md) のまま、実験は API キー：課金が分かれて実験の費用を正確に測れるが、本人がリスクを嫌った。費用は観測の記録（`gen_ai.usage.*` とトークン数）から実験用の本ごとに数えれば、利用枠の中でもおおよそ測れる。
- 実験用に別のサブスクリプションを契約する：本番の利用枠は食わないが、今の実験の量では要らない。上の「見直す条件」の 3 つめに当たったら比べる。

## 結果

- 実験の費用は、課金の明細ではなく観測の記録で測る（実験用の本ごとのトークン数と、価格表から出す目安の金額）。
- [0009](0009-personal-use-subscription.md) の「API キーは使わない」は、実験を含めて例外なしに戻る。
- [product/constraints.md](../product/constraints.md) の C-03、[architecture/crosscutting.md](../architecture/crosscutting.md)・[architecture/context.md](../architecture/context.md) を同じ PR で直した。ロードマップ（2026-12-08）は日付つきの記録なので書き換えない。

## 出典

- [#519](https://github.com/hrt-0522/evertome/issues/519)
- 2026-12-14 の本人の決定（「API キーで動かすのやめよう。ちょっとリスクあるわ」「他の人に使わせないから、まだ」）
- [Claude Code：Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)（Authentication and credential use、Acceptable use）
