# トラブルシューティングガイド

よくある問題と解決方法をまとめたガイドです。

## 目次

- [起動時の問題](#起動時の問題)
- [データベース接続の問題](#データベース接続の問題)
- [暗号化・シークレットの問題](#暗号化シークレットの問題)
- [通知送信の問題](#通知送信の問題)
- [パフォーマンスの問題](#パフォーマンスの問題)
- [Docker関連の問題](#docker関連の問題)

---

## 起動時の問題

### エラー: "FileNotFoundError: config/pipeline.yml"

**症状**:
```
FileNotFoundError: [Errno 2] No such file or directory: 'config/pipeline.yml'
```

**原因**: 設定ファイルが存在しない、またはパスが間違っている

**解決方法**:
```bash
# 現在のディレクトリ確認
pwd

# プロジェクトルートにいるか確認
ls config/pipeline.yml

# 正しいパスを指定して実行
python src/main.py --pipeline /path/to/config/pipeline.yml
```

### エラー: "ModuleNotFoundError: No module named 'src'"

**症状**:
```
ModuleNotFoundError: No module named 'src'
```

**原因**: Pythonパスが正しく設定されていない

**解決方法**:
```bash
# プロジェクトルートから実行
cd /path/to/data-reporting-pipeline
python src/main.py

# または PYTHONPATH を設定
export PYTHONPATH=/path/to/data-reporting-pipeline:$PYTHONPATH
python src/main.py
```

### エラー: "ImportError: cannot import name 'Pipeline'"

**症状**:
```
ImportError: cannot import name 'Pipeline' from 'src.core.pipeline'
```

**原因**: 依存関係が不足している

**解決方法**:
```bash
# 依存関係インストール
pip install -r requirements.txt

# 仮想環境を使用している場合
source venv/bin/activate
pip install -r requirements.txt
```

---

## データベース接続の問題

### エラー: "psycopg2.OperationalError: could not connect to server"

**症状**:
```
psycopg2.OperationalError: could not connect to server: Connection refused
```

**原因**: 
- DBホスト名/ポートが間違っている
- データベースが起動していない
- ファイアウォールでブロックされている

**解決方法**:

1. **接続情報確認**:
```bash
# シークレットファイルを復号化して確認
python scripts/decrypt_secrets.py --key-path databases.postgres1.host
python scripts/decrypt_secrets.py --key-path databases.postgres1.port
```

2. **DB接続テスト**:
```bash
# psqlで接続テスト
psql -h your-db-host -p 5432 -U your-user -d your-database

# または Pythonで接続テスト
python -c "
import psycopg2
conn = psycopg2.connect(
    host='your-db-host',
    port=5432,
    database='your-database',
    user='your-user',
    password='your-password'
)
print('Connection OK')
conn.close()
"
```

3. **ファイアウォール確認**:
```bash
# ポート疎通確認
telnet your-db-host 5432

# または
nc -zv your-db-host 5432
```

### エラー: "psycopg2.OperationalError: FATAL: password authentication failed"

**症状**:
```
FATAL: password authentication failed for user "readonly_user"
```

**原因**: パスワードが間違っている、またはユーザーが存在しない

**解決方法**:

1. **パスワード確認**:
```bash
# シークレットファイルを復号化
python scripts/decrypt_secrets.py --show-passwords
```

2. **ユーザー存在確認**:
```sql
-- データベースに接続して確認
\du

-- または
SELECT usename FROM pg_user WHERE usename = 'readonly_user';
```

3. **パスワード再設定**:
```sql
ALTER USER readonly_user WITH PASSWORD 'new_password';
```

4. **シークレット更新**:
```bash
# secrets/secrets.yml を更新
vim secrets/secrets.yml

# 再暗号化
python scripts/encrypt_secrets.py
```

### エラー: "permission denied for table sensor_readings"

**症状**:
```
permission denied for table sensor_readings
```

**原因**: ユーザーにテーブルの読み取り権限がない

**解決方法**:
```sql
-- 権限付与
GRANT SELECT ON sensor_readings TO readonly_user;

-- 全テーブルに権限付与
GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_user;

-- 将来作成されるテーブルにも権限付与
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO readonly_user;
```

---

## 暗号化・シークレットの問題

### エラー: "ENCRYPTION_KEY not found"

**症状**:
```
ValueError: ENCRYPTION_KEY not found. Please set ENCRYPTION_KEY environment variable.
```

**原因**: 暗号化キーが環境変数に設定されていない

**解決方法**:
```bash
# 環境変数に設定
export ENCRYPTION_KEY="your-encryption-key-here"

# 確認
echo $ENCRYPTION_KEY

# または .env ファイルに記載
echo "ENCRYPTION_KEY=your-encryption-key-here" > .env

# Dockerの場合
docker-compose down
# .env ファイル確認後
docker-compose up -d
```

### エラー: "cryptography.fernet.InvalidToken"

**症状**:
```
cryptography.fernet.InvalidToken
```

**原因**:
- 暗号化キーが間違っている
- secrets.enc.yml が破損している
- 異なる暗号化キーで暗号化されたファイルを使用

**解決方法**:

1. **正しい暗号化キーを確認**:
```bash
# 社内のシークレット管理システムから取得
# または パスワードマネージャーから取得
```

2. **シークレットを再暗号化**:
```bash
# secrets/secrets.yml が残っている場合
python scripts/encrypt_secrets.py

# secrets/secrets.yml が削除されている場合
# バックアップから復元、または secrets.yml.example からコピー
cp secrets/secrets.yml.example secrets/secrets.yml
# 実際の値を記入
vim secrets/secrets.yml
# 再暗号化
python scripts/encrypt_secrets.py
```

### エラー: "FileNotFoundError: secrets/secrets.enc.yml"

**症状**:
```
FileNotFoundError: [Errno 2] No such file or directory: 'secrets/secrets.enc.yml'
```

**原因**: 暗号化されたシークレットファイルが存在しない

**解決方法**:
```bash
# シークレットファイル作成
cp secrets/secrets.yml.example secrets/secrets.yml

# 実際の値を記入
vim secrets/secrets.yml

# 暗号化
python scripts/encrypt_secrets.py
```

---

## 通知送信の問題

### エラー: "HTTP 400 Bad Request" (Teams)

**症状**:
```
Notification failed: HTTP 400 Bad Request
```

**原因**:
- Webhook URLが無効
- メッセージフォーマットが間違っている

**解決方法**:

1. **Webhook URL確認**:
```bash
# シークレットファイルからWebhook URL取得
python scripts/decrypt_secrets.py --key-path notifiers.teams.webhook_url
```

2. **Webhook URLテスト**:
```bash
# curlで直接テスト
curl -X POST "https://outlook.office.com/webhook/your-url" \
  -H "Content-Type: application/json" \
  -d '{"text": "Test message"}'

# 200が返れば成功
```

3. **新しいWebhook URL取得**:
   - Teamsチャネル設定
   - コネクタ → Incoming Webhook
   - 新規作成
   - URLをコピー
   - secrets.yml を更新・再暗号化

### エラー: "HTTP 404 Not Found" (Teams)

**症状**:
```
Notification failed: HTTP 404 Not Found
```

**原因**: Webhook URLが削除されている、または無効

**解決方法**:

新しいWebhook URLを取得（上記参照）

### エラー: "Connection timeout"

**症状**:
```
requests.exceptions.ConnectTimeout: HTTPSConnectionPool
```

**原因**: ネットワーク接続の問題、またはプロキシ設定

**解決方法**:

1. **ネットワーク接続確認**:
```bash
# outlook.office.com への接続確認
ping outlook.office.com

# HTTPSポート確認
curl -I https://outlook.office.com
```

2. **プロキシ設定**（必要に応じて）:
```bash
# 環境変数設定
export HTTP_PROXY=http://proxy.example.com:8080
export HTTPS_PROXY=http://proxy.example.com:8080
```

---

## パフォーマンスの問題

### 症状: "クエリ実行が遅い"

**原因**: インデックスがない、データ量が多い

**解決方法**:

1. **インデックス確認・作成**:
```sql
-- インデックス一覧
\di

-- インデックス作成
CREATE INDEX idx_sensor_readings_timestamp ON sensor_readings(timestamp);
CREATE INDEX idx_sensor_readings_sensor_id ON sensor_readings(sensor_id);
```

2. **クエリ実行計画確認**:
```sql
EXPLAIN ANALYZE
SELECT * FROM sensor_readings
WHERE timestamp >= CURRENT_DATE - INTERVAL '1 day';
```

3. **チャンク処理使用**:
```python
# config/pipeline.yml
queries:
  - name: large_query
    database_id: postgres1
    query: "SELECT * FROM large_table"
    chunk_size: 10000  # チャンクサイズ指定
```

### 症状: "並列実行が遅い"

**原因**: ワーカー数が最適でない

**解決方法**:

1. **ベンチマーク実行**:
```bash
python scripts/benchmark_worker_count.py --workers 1,2,3,5
```

2. **最適なワーカー数を設定**:
```yaml
# config/pipeline.yml
query_max_workers: 3  # ベンチマーク結果に基づく
calculation_max_workers: 2
```

### 症状: "メモリ不足"

**原因**: 大量データを一度にロード

**解決方法**:

1. **チャンク処理使用**:
```python
for chunk in query_service.execute_chunked_query(
    'postgres1',
    'SELECT * FROM large_table',
    chunk_size=10000
):
    # チャンク毎に処理
    process_chunk(chunk)
```

2. **SQLで集約**:
```sql
-- アプリケーションではなく、DBで集約
SELECT
  DATE(timestamp) as date,
  AVG(temperature) as avg_temp
FROM sensor_readings
GROUP BY DATE(timestamp)
```

---

## Docker関連の問題

### エラー: "Cannot connect to the Docker daemon"

**症状**:
```
Cannot connect to the Docker daemon. Is the docker daemon running?
```

**原因**: Dockerが起動していない

**解決方法**:
```bash
# Dockerデーモン起動（Linux）
sudo systemctl start docker

# Dockerデーモン起動（Mac）
open /Applications/Docker.app
```

### エラー: "port is already allocated"

**症状**:
```
Error starting userland proxy: listen tcp 0.0.0.0:5432: bind: address already in use
```

**原因**: ポートが既に使用されている

**解決方法**:

1. **使用中のプロセス確認**:
```bash
# ポート使用確認
lsof -i :5432

# プロセス停止
kill <PID>
```

2. **docker-compose.yml でポート変更**:
```yaml
ports:
  - "5433:5432"  # ホストポートを変更
```

### エラー: "No space left on device"

**症状**:
```
Error: No space left on device
```

**原因**: ディスク容量不足

**解決方法**:
```bash
# Docker イメージ・コンテナのクリーンアップ
docker system prune -a

# ログファイル削除
rm logs/*.log

# 古いボリューム削除
docker volume prune
```

---

## デバッグ方法

### デバッグモードで実行

```bash
# 詳細ログ出力
python src/main.py --debug

# ログファイルに出力
python src/main.py --debug --log-file debug.log
```

### Python対話モードでテスト

```python
# Pythonインタラクティブシェル起動
python

# モジュールインポート
from src.core.pipeline import Pipeline

# パイプライン初期化
pipeline = Pipeline(
    config_path='config/pipeline.yml',
    secrets_file='secrets/secrets.enc.yml',
    dry_run=True
)

# ステップ毎に実行
# ...
```

### ログファイル確認

```bash
# アプリケーションログ
tail -f logs/app.log

# エラーログ
tail -f logs/error.log

# 特定のキーワードで検索
grep "error" logs/app.log
grep "Database connection" logs/app.log
```

---

## サポート

上記の方法で解決しない場合:

1. **ログファイル収集**:
```bash
tar -czf debug-logs-$(date +%Y%m%d).tar.gz logs/
```

2. **設定ファイル確認**:
```bash
# 機密情報を除外してコピー
cat config/pipeline.yml
```

3. **社内サポートに連絡**:
   - インフラチーム（インフラ・Docker関連）
   - DBチーム（データベース関連）
   - セキュリティチーム（シークレット・権限関連）

4. **GitHub Issueを作成**（該当する場合）:
   - エラーメッセージ
   - 実行環境（OS、Pythonバージョン等）
   - 再現手順
