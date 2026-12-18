# 本の情報源

generation/domain/sources の Broker が開始時の Policy と現在の許可の共通部分だけをアダプターへ渡す。未設定の既存本は従来の Web、空の routes は取得なし。Evidence は資料・版・箇所・引用を持つ。再検索で一致しなければ採用しない。

## Web

source_web は HTTPS の 443、ASCII の DNS 名、英数字と . _ ~ - / のパスに限定する。認証情報、クエリ、符号化、ドット区間は拒否する。exact は URL 一致、tree はスラッシュ境界、host は同じホスト、subdomains はその子孫も許す。指定ページと先頭の許可リンク3件をローカル検索する。転送は各回同じ判定を通し、公衆 IP に固定して TLS の名前を検証する。汎用検索は範囲を保証できないため使わない。

## RAG

source_rag.Index.put でページ順の原文・版・閲覧者を一括置換する。800文字ごとに40文字重ね、連続2文字の転置索引を作る。閲覧者と資料群で絞って一致数上位4件を返す。原文の場所はページ.断片。削除は delete。再照合も同じ読み取り専用 SQL を通す。

## MCP クライアント

source_mcp は運用者が登録した HTTPS 接続先にだけ MCP 2025-06-18 の JSON 要求を送る。SSE のみのサーバーと転送は非対応。検索は読み取り専用として登録した search / search_documents（query, uri → structuredContent.uris）に限る。候補の本文は捨て、登録済み URI 完全一致の resources/read で閲覧権限を再確認する。認証は token_env が示す環境変数から取得する。

## 本の設定

Library.validate_sources が保存前に運用側の接続定義と索引の閲覧権を照合する。新規は最初の book.json に保存し、変更は既存の ETag 付き PATCH で停止中に行う。運用者が設定する単一の閲覧主体ごとにサーバーを分離する。
