# テストの方針

どんなテストを、何のために、どこに置き、CI でどう回すかです。直すときの手順（テストを先に書いて落ちるのを見る）は [contributing.md](contributing.md) の 0 節、出す前に回すコマンドは 4 節、API の決まりは 5 節にあります。

## 1. 考え方

- **抜けは人の注意ではなく、プログラムで止める**。決まりを決めたら、それを確かめるテストか CI の検査を同じ PR で足す
- **利用枠を使わない**。テストは本物の Claude を呼ばない。エージェントの代わりに作り物のセッション（2 節の 5）を使う
- **本物で確かめられるものは本物で**。ファイル・ロック・git・サーバー・ブラウザは、偽物より本物を一時フォルダで動かす
- **決定的に**。時刻は `FakeClock`（tests/support.py）、手元の git の設定とアプリのログインの置き場所は tests/conftest.py が毎回一時フォルダに切り替える
- **待たない**。作り物のセッションは画面向けに 1 歩 0.4 秒ほど待つが、テストでは tests/conftest.py が環境変数 `EVERTOME_SIMULATE_STEP_SECONDS` を 0 にし、テストが起こすループのプロセス（`evertome loop --simulate`）も待たない。待ちだけで pytest の 6 割を使っていた（#406）。途中で止めるテストのように間が要るときは、そのテストで値を渡す。時間で待つより、状態が変わるのを待つ形にする

## 2. テストの種類

| # | 種類 | 何を確かめるか | 置き場 | 道具 | CI |
| --- | --- | --- | --- | --- | --- |
| 1 | 単体 | 規則と計算（domain・common）、エンジンのグラフと実行（workflow） | tests/domain/・tests/common/・tests/workflow/ | pytest | Python ジョブ |
| 2 | 使い方の場面 | application の使い方の場面を、本物のファイルで通す（要件・計画・執筆・仕上げ・修正、見回り、台帳） | tests/generation/application/ | pytest・pytest-asyncio | Python ジョブ |
| 3 | 部品（adapters） | 外とつなぐ部品が約束（ports）どおりに動くか。Claude の実行器は SDK の型の偽物の流れで、保存・git・公開は本物のファイルと手元の bare リポジトリで | tests/adapters/ | pytest | Python ジョブ |
| 4 | API | 画面のサーバーの操作（入口・答え・失敗の形・送り元とトークンの守り） | tests/entrypoints/api/test_*_api.py | FastAPI の TestClient | Python ジョブ |
| 5 | 作り物のセッション | グラフを利用枠なしで最後まで動かす。フックも本物と同じ順に呼ぶので、道具のスパン・守るパスの拒否まで同じ経路を通る | src/evertome/generation/adapters/fake/session.py（使う側は tests/generation/application/conftest.py の `run_plan` など） | `make_runner(..., simulate=True)` | Python ジョブ |
| 6 | 画面 | ビルドした画面を本物のサーバーと Chromium で動かし、人の操作の流れを通す | tests/entrypoints/api/test_screen_*.py | Playwright（`needs_chromium`） | Python ジョブ（Chromium を入れる） |
| 7 | 同時に動くこと | 画面のサーバーとループが同じファイルを同時に書いても更新が消えないか | tests/generation/application/test_concurrent_writes.py・tests/process_workers.py | multiprocessing | Python ジョブ |
| 8 | API の約束 | api/openapi.json がコードと合うか、型を付けていない操作の一覧に済んだものが残っていないか、失敗が Problem Details か | tests/entrypoints/api/test_openapi.py | pytest | Python ジョブ |
| 9 | API の約束（叩いて確かめる） | 型を付けた操作に、約束から作った要求（境目の値・おかしな値を含む）を送り、5xx にならない・答えの状態の番号と中身が約束どおりかを確かめる。外に出る操作は外に出ない形にしてから叩く | tests/entrypoints/api/test_contract.py | Schemathesis | Python ジョブ |
| 10 | API の約束（外から） | 型・失敗の形・operation_id の決まり、前のバージョンの呼び出し側を壊していないか、画面の型が約束と合うか | api/spectral.json・.github/workflows/ci.yml | Spectral・oasdiff・openapi-typescript | API の約束と画面のジョブ |
| 11 | 層の向き・型 | 層の向き（entrypoints → application → domain・workflow → common）、内側が adapters と外部のライブラリを直接使わないこと、ports と adapters の型の一致 | pyproject.toml の `[tool.importlinter]`・`[tool.pyright]` | import-linter・pyright | Python ジョブ |
| 12 | 画面のソース | 型・書き方・整形、ビルドした画面がソースと合うか | clients/web/ | tsc・oxlint・prettier | API の約束と画面のジョブ |
| 13 | 文書 | 揃える文書の表に抜けがないか、設計資料のサイトがコードとずれていないか、同梱の使い方のリンクと、画面のページ・ボタン・場所の名前が使い方に全部出ているか、文書に書いた `evertome` のコマンドが CLI にあるか | tests/docs/ | pytest（サイトは Chromium も） | Python ジョブ |
| 14 | 開発の決まりの道具 | PR の決まり・文書の鮮度・Issue の見回りのスクリプト、手で試す要求の集まり（api/bruno/）が約束とずれていないか | tests/scripts/ | pytest | Python ジョブ |
| 15 | PR の決まり・文書の鮮度 | ブランチ名と `Closes #番号`、コードと一緒に文書を直したか | scripts/check_pr_rules.py・scripts/check_docs_freshness.py | Python | PR の決まり・文書の鮮度のジョブ |

置き場の決まり：tests/ の下は src/evertome/ と同じ形にする（tests/generation/application/phases/write/ は src/evertome/generation/application/phases/write/ を確かめる）。共通の作り物は tests/support.py・book_fixtures.py・pdf_fixtures.py・link_log_fixtures.py に置く。

## 3. どれを書くか

| 変えるもの | 書くテスト |
| --- | --- |
| 規則・計算（domain） | 単体。境目の値は `parametrize` で並べる |
| エンジン（workflow） | 単体。本のことを持ち込まない（作り物のノードで書く） |
| 使い方の場面（application） | 使い方の場面。エージェントの答えは作り物のセッションの responder で決める |
| 外とつなぐ部品（adapters） | 部品のテスト。本物を手元で動かせるもの（ファイル・git）は本物で |
| API の操作 | API のテスト。操作を足したら `uv run evertome openapi` で約束を書き出し直す（8〜10 が食い違いを止める）。型を付けた操作は 9 が自動で叩く |
| 画面の操作の流れ | 画面のテスト（Playwright）。部品の見た目だけの変更は書かなくてよい |
| 文書だけ | 要らない（tests/docs が表とリンクを確かめる） |

不具合を直すときは、まずその不具合で落ちるテストを書く（contributing.md 0 節の 3）。

仕事（202）を待つ API のテスト：tests/entrypoints/api/conftest.py の `client` は `with TestClient(...)` の中で渡し、同じプロセスの中でワーカーを動かす（`inline_worker=True`）。待つのは同じ conftest の `run_job`・`wait_for_job`。ワーカーそのものの動き（取り合い・止まったワーカーの後始末・取り消し）は tests/generation/application/test_job_worker.py で、偽の時計と `tick()` で確かめる（[ADR 0079](../adr/0079-run-jobs-in-a-worker-process.md)）。

## 4. CI で回すもの

CI（.github/workflows/ci.yml）は PR と main への push で、次のジョブを回します。全部通ると `automerge` の付いた PR がマージされます（contributing.md 0 節の 6）。

| ジョブ | 回すもの |
| --- | --- |
| PR の決まり・文書の鮮度 | scripts/check_pr_rules.py、scripts/check_docs_freshness.py（片方が落ちても両方回す） |
| Python | `uv sync --locked`、Chromium を入れる、`ruff check`、`lint-imports`、`pyright`、`ruff format --check`、`pytest -q`、Terraform の `fmt -check`・`validate`（infra/。#399） |
| API の約束と画面 | Spectral、oasdiff（壊す変更）、`npm ci`、API の型の食い違い、`npm run check`、画面のビルドと Release への添付（同じ印の添付があれば中身が同じかを確かめる。ADR 0090） |

GitHub は分をジョブごとに切り上げて数えるので、短い検査は同じジョブのステップにまとめる（[ADR 0071](../adr/0071-ci-minutes-fewer-jobs-shorter-waits.md)。#407）。ジョブを足すときは、今のジョブのステップにできないかを先に考える。

**下書き（draft）の PR** では重い検査（Python・API の約束と画面）を動かさない（#408）。ラベルのない PR は準備完了にしたときに全部動く。

**文書だけの PR**（変えたファイルが全部 docs/ の下か .md）では、Python のジョブは `pytest -q tests/docs` だけを回し、API と画面のジョブは中身を飛ばして成功で終える（scripts/ci_scope.py。#235）。.github/ を変えた PR と main への push では、いつも全部を回す。

道具（Chromium・Tailwind の CLI）が要るテストには `needs_tools("chromium")` の印を付ける（`tests/tools.py`。画面のテストの `needs_chromium` も同じ印）。道具がないとき、手元では飛ばし、`REQUIRE_TEST_TOOLS=1` のところでは落とす。CI の pytest は `REQUIRE_TEST_TOOLS=1` で動き、道具を入れてから回すので、道具が要るテストが CI で黙って飛ぶことはない（#398）。文書だけの PR の `pytest -q tests/docs` は道具を入れないので、そこでは飛ぶ。

手元で入れるには `uv run playwright install chromium` と、Tailwind の CLI は `uv run python -c "import pytailwindcss; from evertome.generation.adapters.rendering.browser import TAILWIND_VERSION; pytailwindcss.install(TAILWIND_VERSION)"`。クラウドの開発環境は、Playwright の置き場（cdn.playwright.dev・playwright.download.prss.microsoft.com）を許した専用の環境で動かす（ない環境では Chromium が入らず、画面のテストが飛ぶ）。

## 5. 回さないもの

- **本物のエージェント**：利用枠を使い、答えが毎回変わるので CI では回さない。指示や役を変えたときに本物で確かめる場は、まだない（未決 1）
- **本物の外のサービス**：GitHub・Cloudflare・Claude のログインは、手元の bare リポジトリ（`LocalBackupRepositories`）や偽物に置き換える

## 6. 未決

| # | 何を | 推奨 |
| --- | --- | --- |
| 1 | 本物のエージェントで確かめる場（指示・役を変えたとき） | 評価の設計（[design/evaluation.md](../design/evaluation.md)）の外からの採点に乗せ、CI とは別に手で起こす。チャット欄は #126 |
| 2 | 画面（clients/web/）の部品の単体テスト | 今は型と画面のテスト（2 節の 6）で足りている。画面の中に計算が増えたら Vitest を足す |
| 3 | テストが通った範囲（カバレッジ）を測るか | 測って数字を見るだけにし、下限で落とすのは決めない（数字合わせのテストを生まないため） |
