# Issue 619 — Codex

- Issue：https://github.com/hrt-0522/Evertome/issues/619
- ブランチ：fix/619-sdist-web（origin/main 2142c2e から作成）
- 変更範囲：pyproject.toml と tests/entrypoints/test_web_build.py。CI と配信経路は変更しない。

## 2026-12-18 17:07 UTC — 配布用の画面を中間 sdist に残す

- 実施内容：ADR 0090・#495 に沿い、Hatch の artifacts を sdist と wheel で共有。配布用 static の index.html、.source-id、assets 直下の JS・CSS・WOFF2・SVG・PNG・ICO に限定した。
- 判断理由：既定の uv build は中間 sdist から wheel を作る。wheel 専用の指定ではこの段階で画面が消えていた。画面の配置方法は従来どおり。新しい種類の成果物を採用するときは対象とテストを見直す。
- 検証：先に回帰テストを追加し、修正前は模擬画面 8 件が sdist から欠落して失敗。修正後は pytest -q tests/entrypoints/test_web_build.py 22 件、Ruff、uv lock --check 成功。模擬の .env・ソースマップ・メモは除外。npm run build の出力を src/evertome/entrypoints/api/static に配置し、通常の uv build で sdist・wheel とも 228 件のパス・内容が一致。画面なしでも両形式が作れ、画面は 0 件。成果物は Git の対象外。
- 残件の Issue：なし
- 次の一手：Draft PR で同梱範囲とテストをレビューする。
