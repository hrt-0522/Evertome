# Issue 645 — Codex

- Issue [#645](https://github.com/hrt-0522/Evertome/issues/645) と [#646](https://github.com/hrt-0522/Evertome/issues/646) を同じ Draft PR で扱う。
- ブランチ `fix/645-646-review-recovery`。668afa2 から開始。依頼元の了解で push 前に codex/ から改名。
- 変更範囲は generation の計画、執筆、仕上げ、改稿、共通の判定、関連テストと構成資料。

## 2026-12-24 01:47 UTC — Draft PR 用の引き継ぎ

- 実施内容と判断理由。固定表示と矛盾する自動規約を部の例だけ変えても再発する。構成に戻し、明示要件は変えず、上限では担当と未達を残す。査読対象の構成・部の指紋で変更を判定し、機械検査上限で残る旧査読は未確認として記録。旧根拠を現行版の修正指示に使わない。自由文の意味の再確認は次の査読を要する。
- 設計保留の未執筆章は欠損修復から外す。新しい設計の承認後は執筆と仕上げを再開。実在する欠損は修復し、次の修正直前に解消済みの指摘を見送る。各問を独立に計算する指示を渡し、改稿査読の値・確認範囲の不備は既存の上限内で同じ査読担当へ返す。
- 修正前に規約の見落とし、旧査読の混在、改稿からの戻り漏れ等6件と、査読記録だけの誤りで再修正する失敗を一時データで再現。下記の回帰試験では計画査読、機械検査上限、仕上げ、改稿と、自動回復の両経路を確認した。
- 残件の Issue は [#645](https://github.com/hrt-0522/Evertome/issues/645)。次は依頼元が Draft 差分と CI を確認し、Ready 化以降と運用検証を判断する。

### 複雑度の実測

#631 着手前は #632 の親。全体は src/evertome、生成はその下の generation。上位は点数順、同点はパスと名前の降順。生成の最大は41から35に下がったが、全体の11以上は3件増えた。

|版|範囲|ファイル|物理行|関数|80行超|11以上|最大|上位3関数（点）|
|---|---|---:|---:|---:|---:|---:|---:|---|
|386aac1|全体|307|38389|1936|10|59|30|inspect_source 30、`__call__` 26、run_session 25|
|386aac1|生成|164|23784|1268|7|47|30|inspect_source 30、run_session 25、design_markdown 23|
|668afa2|全体|316|41602|2033|19|86|41|reader_errors 41、verify 41、check_outline 35|
|668afa2|生成|172|26601|1353|15|71|41|reader_errors 41、check_outline 35、exercise 33|
|今回|全体|317|42077|2054|20|89|41|verify 41、check_outline 35、practice_issues 34|
|今回|生成|173|27076|1374|16|74|35|check_outline 35、practice_issues 34、reader_errors 33|

リポジトリ直下で以下を一時ファイルに保存し `python /tmp/metrics645.py 386aac1 668afa2 HEAD`。関数は def 行から終端まで。内側の関数は個別集計し、外側の分岐に含めない。

```python
import ast, subprocess, sys
def score(n):
    if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)): return 0
    cost=len(n.values)-1 if isinstance(n,ast.BoolOp) else int(isinstance(n,(ast.If,ast.For,ast.AsyncFor,ast.While,ast.ExceptHandler,ast.IfExp)))
    return cost+sum(map(score,ast.iter_child_nodes(n)))
for rev in sys.argv[1:]:
    paths=subprocess.check_output(['git','ls-tree','-r','--name-only',rev,'src/evertome/']).decode().splitlines()
    for prefix in ('src/evertome/','src/evertome/generation/'):
        files=lines=0
        rows=[]
        for path in paths:
            if not path.startswith(prefix) or not path.endswith('.py'): continue
            src=subprocess.check_output(['git','show',rev+':'+path]).decode()
            files+=1
            lines+=len(src.splitlines())
            for n in ast.walk(ast.parse(src)):
                if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    rows.append((1+sum(map(score,n.body)),path+':'+n.name,n.end_lineno-n.lineno+1))
        print(rev,prefix,files,lines,len(rows),sum(n>80 for _,_,n in rows),sum(c>=11 for c,_,_ in rows),sorted(rows,reverse=True)[:3])
```

### 検証

- Cloud の .venv で pytest。tests/generation/application の test_review_recovery、test_number_lines は計19件（オフライン Chromium で静的 SVG と操作後を含む）。test_series 16件。工程別の plan、write、finish、revise、test_revisions、test_review_returns、辞書・固定文の関連試験240件。変更後に計画・改稿など150件を再確認。各実行には重複がある。
- tests/docs 124件合格（依存元の非推奨警告1件）。Cloud の file:// 制約のため文書表示は一時的なループバック HTTP、test_gate_records はオフライン描画。リポジトリの判定は変更していない。
- ruff check と format --check（src tests scripts）、pyright、lint-imports 14規則、git diff --check、scripts/build_docs_data.py 再生成、clients/web の npm run check（312件）と npm run build を確認。
- 変更範囲を対象にし Python 全スイートは未実施。実モデル・既存の本・運用反映・公開・Ready 化・マージは依頼範囲外。Draft CI は PR 作成後に Issue へ記録する。
- 01:52 UTC 追記。site/test_lessons と generation/domain が214件合格。test_review_recovery、test_review_returns、test_number_lines、test_practice_graph の合同実行は45件合格、キャッシュ指定のない掲載コード1件をスキップ。Cloud の検証用 lab-v1 キャッシュを EVERTOME_LAB_RUNTIME に指定してその1件も合格。最終差分で上記19件を再確認した。

## 2026-12-24 02:12 UTC — Ready 済み [#647](https://github.com/hrt-0522/Evertome/pull/647) の追加修正

- [重い CI](https://github.com/hrt-0522/Evertome/actions/runs/51486581902) と同じ Finishing.require_recheck の登録漏れを再現。前回の関連試験に test_records が含まれていなかった。書き込み一覧に登録し、修正前は新しい5件が失敗することも確認。
- 完了判定と pending への更新を同じ lock.hold() で囲んだ。completed と awaiting_human は保存1回、状態なし・pending・処理中は保存0回。実際の共有ロックを保持した再計画からの呼び出しも、外側の保持と解放を確認。既存の検査条件と CI 設定を維持。
- test_records と test_file_lock 計24件合格。test_review_returns と test_review_recovery も含めた合同実行は51件合格（重複あり）。Ruff 検査・整形、lint-imports 14規則、pyright（設定対象 src）、git diff --check 合格。対象外の test_records.py 単独の型検査は 8442267 と同じ既存6件（代役の引数名と AST.lineno）。新規エラーなし。
- 645 のメモと同じ AST 集計で再計測。8442267 から物理行だけ各1行増加。668afa2 比では全体で476行増。前回表の「今回」を以下に更新する。

|範囲|ファイル|物理行|関数|80行超|11以上|最大|上位3関数（点）|
|---|---:|---:|---:|---:|---:|---:|---|
|全体|317|42078|2054|20|89|41|verify 41、check_outline 35、practice_issues 34|
|生成|173|27077|1374|16|74|35|check_outline 35、practice_issues 34、reader_errors 33|

- 残件は [#645](https://github.com/hrt-0522/Evertome/issues/645) と [#646](https://github.com/hrt-0522/Evertome/issues/646)。同じブランチへ通常 push 後の CI・マージ確認は依頼元が担当。実モデル、運用、配信には触れていない。
