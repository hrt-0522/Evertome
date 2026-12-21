# 学習率を変えて試す教材の見本

既存の整数エディタ、勾配降下のアニメーション、手順の SVG、字幕付き動画を同じ説明に置く例です。
下の画面は学習率を 150% に変えて実行し、3 歩進めたところです。橙色の点と、表で色の付いた行が対応します。

![学習率150%の3歩目。位置は−32、損失は1024。右端の列と動画には初期例の25%が残る](linked-learning-workspace.png)

## 手元で試す

FFmpeg（libvpx-vp9）と ffprobe、プロジェクト指定の Tailwind CLI が必要です。
リポジトリのルートで、まだ存在しない出力先を指定します。

```sh
uv sync --locked
uv run python -c "import pytailwindcss; from evertome.generation.adapters.rendering.browser import TAILWIND_VERSION; pytailwindcss.install(TAILWIND_VERSION)"
uv run python scripts/build_workspace_example.py .venv/lesson-example
uv run python -m http.server 3000 --bind 127.0.0.1 --directory .venv/lesson-example
```

ブラウザで `http://127.0.0.1:3000/chapters/ch01.html` を開きます。Worker を使うので HTTP で読みます。
見本は一時フォルダに作った設計書と短い例文から、章の機械検査、再構築、配布用アーカイブの作成と展開を通して作ります。既刊の読み込み、推論、公開は行いません。

1. **実行**を押して初期例の 25% を確かめます。x は 4 から始まり、更新ごとに半分になります。4 歩後は x = 0.25、損失は 0.0625 です。
2. コードの `25` を `150` に変えて**実行**します。**一歩進む**で 4、−8、16、−32、64 と原点をまたぐ動きを追えます。4 歩後の損失は 4096 です。図は全ステップに合わせて伸縮するため、大きさは数表で比べます。
3. **再生**と**一時停止**で点の位置を確認します。下の動画は初期例のままです。**初期化**でコード、学習率、位置、数表を戻せます。

## 設計と検査

説明ごとの設定は [紙面と配布の仕様](../design/delivery.md#教材を含む本) を参照してください。
`uv run pytest -q tests/generation/domain/test_materials.py tests/generation/application/site/test_lessons.py` で検査します。
Chromium が必要です。全ての道具を用意して `REQUIRE_TEST_TOOLS=1` で実行してください。

設計書でコードの出力と学習率が食い違うと章の検査と再構築が止まります。設計を修正して再検査します。
ブラウザ検査では、配布した初期コードだけを意図的に変えて実行し、不一致を検出して図を保つこと、元に戻すと実行できることも確かめます。
