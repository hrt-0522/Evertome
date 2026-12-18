# 本の情報源

generation/domain/sources の Broker が開始時の Policy と現在の許可の共通部分だけをアダプターへ渡す。未設定の既存本は従来の Web、空の routes は取得なし。Evidence は資料・版・箇所・引用を持つ。再検索で一致しなければ採用しない。

## Web

source_web は HTTPS の 443、ASCII の DNS 名、英数字と . _ ~ - / のパスに限定する。認証情報、クエリ、符号化、ドット区間は拒否する。exact は URL 一致、tree はスラッシュ境界、host は同じホスト、subdomains はその子孫も許す。指定ページと先頭の許可リンク3件をローカル検索する。転送は各回同じ判定を通し、公衆 IP に固定して TLS の名前を検証する。汎用検索は範囲を保証できないため使わない。
