# テンプレートの不足と再検査

生成済みの本のフォルダを渡す。別の本には別のフォルダ名（本の ID）を使う。
同じ本の改訂後は同じ ID で、前回の JSON を渡す。書き出し先は本の外に置く。

```sh
uv run python -m evertome.entrypoints.template_feedback books/a books/b > before.json
uv run python -m evertome.entrypoints.template_feedback books/a books/b --before before.json > after.json
```

- 確定した最新の設計書の各項目、最後の計画レビュー、各章の執筆・内容検査・出典検査のそれぞれ最新の記録を読む。再検査時にはまだある不足を引き続き記録する。
- gaps は教材の種類と need（機能名）別に、影響した本の数、次に章の数の順に並ぶ。表記の全半角・英字の大小・空白をそろえる。同義語の統合は人が判断する。同じ章の別の設定は examples に残し、件数は増やさない。
- targets には本・章、学習目標、テンプレートの版、試した設定と代替が入る。proposal を見て、共通化するかを決める。individual は部品の不具合や設定ミス。共通化の根拠に数えない。
- checks は対象章を一時的な写しで組み直した機械検査の結果。前回対象だった章も再検査する。comparison の removed は消えたエラー、added は新たなエラー。no_longer_reported と newly_reported は記録から消えた不足と新たな不足を示す。エラーがなくても表現の不足が解消したとは限らない。gaps の変化と学習目標をあわせて確認する。

動画には FFmpeg と ffprobe、旧形式の図には Chromium が必要。検査は手元で行い、AI の呼び出し、読者の履歴収集、外部への報告、変更の取り込み、再公開はしない。
