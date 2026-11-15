# 開発の約束

ブランチ・コミット・PR の書き方と、出す前に確かめることです。コードの置き場所は [architecture.md](architecture.md) にあります。

2026-11-12 から、コミットのメッセージを [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) にそろえます。それより前のコミットは書き換えません。

## 1. コミットのメッセージ

```text
<type>(<scope>): <要約>

<本文（なくてもよい）>

<フッター（なくてもよい）>
```

- **type**：必ず書く。下の表から選ぶ。
- **scope**：なくてもよい。書くなら、変えた場所の名前（下の表）。
- **要約**：日本語で、何をしたかを 1 行で書く。「〜する」の形にする。
- **本文**：要約の後に 1 行空けて、理由や細かい変更を書く。
- **フッター**：本文の後に 1 行空けて書く。今は `Co-Authored-By:` などに使う。

### 1.1 type

| type | 使うとき |
| --- | --- |
| feat | 新しい機能を足す |
| fix | 不具合を直す |
| refactor | 振る舞いを変えずに、構成や書き方を変える |
| perf | 速くする・利用枠を減らす |
| docs | ドキュメントだけを変える |
| test | テストだけを足す・直す |
| ci | CI（.github/workflows）を変える |
| build | 依存（pyproject.toml・uv.lock・package.json）やビルドの仕組みを変える |
| chore | 上のどれにも当たらない片付け |

1 つのコミットが 2 つの type にまたがるなら、コミットを分ける。

### 1.2 scope

| scope | 場所 |
| --- | --- |
| workflow・application・adapters・entrypoints・common・domain | src/textbook_creator/ の同じ名前のフォルダ |
| web | 画面（web/） |
| genres | ジャンルの設定（移行の PR 5 から） |

### 1.3 互換性を壊す変更

books/ の保存の形や、コマンドの使い方のように、今ある本や使い方が動かなくなる変更は、type の後に `!` を付け、フッターに `BREAKING CHANGE:` と移行の仕方を書く。

```text
feat(adapters)!: books/ の book.json に形の版を持たせる

BREAKING CHANGE: 古い本は初めて開いたときに版 1 として読み、版 2 に書き換える
```

### 1.4 例

```text
refactor(workflow): engine を workflow・adapters・application・common・entrypoints に分ける
feat(genres): 投資のジャンルの設定を足す
fix(book): 修正項目の判定が英語で書かれないようにする
docs: コードの構成の約束を docs/architecture.md に書く
ci: import-linter で層の向きを検査する
```

## 2. ブランチ名

```text
<type>/<英語のケバブケース>
```

- type はコミットと同じもの。新しい機能は `feat/`（前に使っていた `feature/` はやめる）。
- 後ろは、何をするブランチかが分かる英語の短い名前にする（例：`refactor/workflow-package`、`feat/genre-profile`、`fix/judge-language`）。
- main から切り、1 つのブランチで 1 つの PR にする。

## 3. PR

- **タイトル**：コミットと同じ形（`<type>(<scope>): <要約>`）。コミットが 1 つなら、`gh pr create --fill` でそのコミットの要約がタイトルになる。
- **本文**：何を変えたか、なぜか、どう確かめたか。
- **マージ**：CI が全部通ってからマージする。

## 4. 出す前に確かめること

Python：

```bash
uv run pytest -q
uv run ruff check src tests
uv run ruff format --check src tests
uv run lint-imports
uv run pyright
```

画面（web/）：

```bash
cd web
npm run check
npm run build
```

画面のソースを変えたら、`npm run build` で作り直した `src/textbook_creator/entrypoints/api/static` も同じコミットに入れる（CI が食い違いを検査する）。

設計資料のサイト（docs/site/）：クラス・グラフ・役・API・モジュールを変えたら、`uv run python scripts/build_docs_data.py` で `docs/site/data/generated.js` を書き出し直し、同じコミットに入れる。流れ・シーケンス・状態の図（`docs/site/data/architecture.js`・`detailed.js`）は手で書いているので、振る舞いを変えたら合わせて直す。どちらも `tests/docs/test_docs_site.py` が、コードとずれていないかを確かめる。
