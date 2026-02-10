# 本番デプロイ手順書

このドキュメントでは、データレポーティングパイプラインを本番環境にデプロイする手順を説明します。

## 前提条件

- Docker / Docker Compose がインストールされている
- PostgreSQLデータベースへのアクセス権限（読み取り専用推奨）
- Microsoft Teams Incoming Webhook URL
- 暗号化キー（社内で管理、またはnewly生成）

## デプロイ手順

### 1. リポジトリのクローン

```bash
# リポジトリをクローン
git clone https://github.com/your-org/data-reporting-pipeline.git
cd data-reporting-pipeline

# または既存のディレクトリに配置
cp -r /path/to/data-reporting-pipeline /opt/data-reporting-pipeline
cd /opt/data-reporting-pipeline
```

### 2. シークレット設定

#### ステップ2-1: シークレットファイル作成

```bash
# テンプレートをコピー
cp secrets/secrets.yml.example secrets/secrets.yml

# シークレットファイルを編集
vim secrets/secrets.yml
```

**secrets/secrets.yml に記入する内容**:

```yaml
databases:
  postgres1:
    host: "本番DBホスト名"
    port: 5432
    database: "本番DB名"
    user: "readonly_user"  # 読み取り専用ユーザー推奨
    password: "本番DBパスワード"

notifiers:
  teams:
    webhook_url: "https://outlook.office.com/webhook/実際のURL"
```

#### ステップ2-2: 暗号化キー設定

```bash
# 暗号化キーを環境変数に設定
export ENCRYPTION_KEY="社内で管理されている暗号化キー"

# または .env ファイルに記載
echo "ENCRYPTION_KEY=社内で管理されている暗号化キー" > .env
chmod 600 .env
```

**暗号化キーが未作成の場合**:

```bash
# 新規に暗号化キーを生成
python scripts/generate_encryption_key.py

# 出力されたキーを安全に保管
# 例: パスワードマネージャー、社内シークレット管理システム
```

#### ステップ2-3: シークレットを暗号化

```bash
# シークレット暗号化
python scripts/encrypt_secrets.py

# 実行結果確認:
# ✓ Secrets encrypted successfully to: secrets/secrets.enc.yml
```

#### ステップ2-4: 平文ファイル削除

```bash
# 平文シークレットファイルを削除
rm secrets/secrets.yml

# または安全な場所にバックアップ
mv secrets/secrets.yml ~/secure_backup/
chmod 600 ~/secure_backup/secrets.yml
```

### 3. データベース設定（読み取り専用ユーザー作成）

**PostgreSQLの場合**:

```sql
-- 読み取り専用ユーザー作成
CREATE USER readonly_reporter WITH PASSWORD 'secure_password_here';

-- データベースへの接続権限
GRANT CONNECT ON DATABASE your_database TO readonly_reporter;

-- スキーマ使用権限
GRANT USAGE ON SCHEMA public TO readonly_reporter;

-- テーブルの読み取り権限
GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_reporter;

-- 将来作成されるテーブルにも自動的に権限付与
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO readonly_reporter;

-- 確認
\du readonly_reporter
```

**MySQLの場合**:

```sql
-- 読み取り専用ユーザー作成
CREATE USER 'readonly_reporter'@'%' IDENTIFIED BY 'secure_password_here';

-- データベースの読み取り権限
GRANT SELECT ON your_database.* TO 'readonly_reporter'@'%';

-- 確認
SHOW GRANTS FOR 'readonly_reporter'@'%';
```

### 4. パイプライン設定調整

```bash
# パイプライン設定ファイル編集
vim config/pipeline.yml
```

**調整すべき項目**:

- `databases`: 実際のデータベースID
- `queries`: 実際のSQLクエリ
- `calculations`: 必要な統計計算
- `notification_channels`: 通知先（teams, slack等）
- `query_max_workers`: DBの数に応じて調整（2-5推奨）
- `calculation_max_workers`: CPU数に応じて調整（2-3推奨）

### 5. Docker Composeでデプロイ

#### ステップ5-1: 環境変数設定

```bash
# .env ファイルを確認
cat .env

# 必須: ENCRYPTION_KEY が設定されているか確認
```

#### ステップ5-2: Docker イメージビルド

```bash
# イメージビルド
docker-compose build

# または
docker build -t data-reporter:latest .
```

#### ステップ5-3: コンテナ起動

```bash
# バックグラウンドで起動
docker-compose up -d

# ログ確認
docker-compose logs -f reporter
```

#### ステップ5-4: 初回手動実行（テスト）

```bash
# コンテナ内で手動実行
docker-compose exec reporter python src/main.py --dry-run

# 実際に通知を送信
docker-compose exec reporter python src/main.py

# Teamsチャネルでレポート受信を確認
```

### 6. cron設定確認

```bash
# cron設定確認
docker-compose exec reporter crontab -l

# 出力例:
# 0 9 * * * cd /app && python src/main.py >> /app/logs/cron.log 2>&1

# cronログ確認
docker-compose exec reporter tail -f /app/logs/cron.log
```

### 7. スケジュール調整（必要に応じて）

**docker-compose.yml のcron設定を変更**:

```yaml
# 毎日9時 → 毎日21時に変更
command: |
  bash -c "
  echo '0 21 * * * cd /app && python src/main.py >> /app/logs/cron.log 2>&1' > /etc/cron.d/reporter-cron &&
  ...
  "
```

変更後、コンテナを再起動:

```bash
docker-compose restart reporter
```

## 動作確認

### ヘルスチェック

```bash
# コンテナステータス確認
docker-compose ps

# ヘルスチェック
docker-compose exec reporter python -c "from src.core.pipeline import Pipeline; print('OK')"
```

### ログ確認

```bash
# アプリケーションログ
docker-compose exec reporter tail -f /app/logs/app.log

# エラーログ
docker-compose exec reporter tail -f /app/logs/error.log

# cronジョブログ
docker-compose exec reporter tail -f /app/logs/cron.log
```

### メトリクス確認

```bash
# 最新の実行結果を確認
docker-compose exec reporter tail -n 100 /app/logs/app.log | grep "Pipeline completed"
```

## トラブルシューティング

### コンテナが起動しない

```bash
# ログ確認
docker-compose logs reporter

# よくある原因:
# - ENCRYPTION_KEY が設定されていない
# - secrets/secrets.enc.yml が存在しない
# - config/pipeline.yml の構文エラー
```

### DB接続エラー

```bash
# DB接続テスト
docker-compose exec reporter python -c "
import psycopg2
conn = psycopg2.connect(
    host='your-db-host',
    port=5432,
    database='your-db',
    user='readonly_user',
    password='your-password'
)
print('Connection OK')
"

# よくある原因:
# - DBホスト名が間違っている
# - ファイアウォールでブロックされている
# - ユーザー権限が不足している
```

### Teams通知が送信されない

```bash
# Webhook URL テスト
docker-compose exec reporter python -c "
import requests
response = requests.post(
    'https://outlook.office.com/webhook/your-url',
    json={'text': 'Test message'}
)
print(f'Status: {response.status_code}')
"

# よくある原因:
# - Webhook URLが無効または削除されている
# - ネットワーク接続の問題
# - メッセージフォーマットのエラー
```

## セキュリティ考慮事項

### ✅ 推奨事項

- ✅ **読み取り専用DBユーザー使用**: INSERT/UPDATE/DELETE権限を付与しない
- ✅ **IPホワイトリスト**: DBファイアウォールで接続元を制限
- ✅ **最小権限の原則**: 必要なテーブルのみSELECT権限を付与
- ✅ **暗号化キーの安全な管理**: Docker Secrets、環境変数で管理
- ✅ **定期的なパスワードローテーション**: 3ヶ月毎推奨
- ✅ **ログ監視**: エラーログを定期的に確認
- ✅ **SSL/TLS接続**: DBへの接続を暗号化

### ❌ 禁止事項

- ❌ **管理者権限DBユーザー使用**: セキュリティリスク
- ❌ **平文パスワードの保存**: 必ず暗号化する
- ❌ **公開リポジトリへのシークレットコミット**: .gitignore確認
- ❌ **本番環境でのデバッグモード**: ログに機密情報が出力される可能性

## バックアップとリカバリ

### 設定ファイルのバックアップ

```bash
# 重要ファイルのバックアップ
tar -czf data-reporter-backup-$(date +%Y%m%d).tar.gz \
  config/ \
  secrets/secrets.enc.yml \
  .env

# 安全な場所に保管
mv data-reporter-backup-*.tar.gz ~/backups/
```

### リストア

```bash
# バックアップから復元
tar -xzf data-reporter-backup-YYYYMMDD.tar.gz

# コンテナ再起動
docker-compose restart reporter
```

## スケールアウト（将来拡張）

### 複数インスタンス実行

```bash
# docker-compose.yml で複数レプリカ起動
docker-compose up -d --scale reporter=3

# 各インスタンスが独立して実行される
# ステートレス設計により水平スケーリング可能
```

### Kubernetes対応

```bash
# 将来的にKubernetesでのデプロイも可能
# Deployment, CronJob, Secret, ConfigMap を使用
```

## サポート

問題が発生した場合:

1. **ログ確認**: `docker-compose logs reporter`
2. **ドキュメント参照**: docs/troubleshooting.md
3. **社内サポート**: インフラチーム、DBチームに連絡

---

**デプロイ完了後**:

- ✅ Teamsチャネルで最初のレポートを確認
- ✅ ログファイルを定期的に監視
- ✅ 月次でパフォーマンスレビュー
