# データレポーティングパイプライン

PostgreSQLからデータを取得し、統計計算を行い、Microsoft Teamsに自動レポート送信するパイプラインシステム。

## 特徴

✅ **疎結合なアーキテクチャ** - アダプターパターンで各コンポーネント（DB/計算/通知）を分離  
✅ **複数DB対応** - PostgreSQL、MySQLなど複数データソースから並列クエリ実行  
✅ **並列処理** - ThreadPoolExecutorで高速な並列クエリ・計算  
✅ **セキュアなシークレット管理** - Fernet暗号化でDB認証情報を安全に管理  
✅ **拡張性** - 新しいDB/計算/通知チャネルを容易に追加可能  
✅ **スケジューリング対応** - Docker cron / systemd timers で定期実行  
✅ **本番対応** - エラーハンドリング、リトライ、ログ、メトリクス完備

## アーキテクチャ

```
┌─────────────────────────────────────────────────────────────┐
│                    Main Entry Point                         │
│                    (src/main.py)                            │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              Pipeline Engine (src/core/pipeline.py)         │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐ │
│  │ Step 1  │ -> │ Step 2  │ -> │ Step 3  │ -> │ Step 4  │ │
│  │ Query   │    │  Calc   │    │ Format  │    │ Notify  │ │
│  └─────────┘    └─────────┘    └─────────┘    └─────────┘ │
└──────────────────────┬──────────────────────────────────────┘
                       │
       ┌───────────────┼───────────────┐
       ▼               ▼               ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│QueryService │ │CalcService  │ │NotifService │
│             │ │             │ │             │
│ - parallel  │ │ - parallel  │ │ - Teams     │
│ - chunked   │ │ - pandas    │ │ - Slack     │
│             │ │ - numpy     │ │             │
└──────┬──────┘ └──────┬──────┘ └──────┬──────┘
       │               │               │
┌──────▼──────────────────────────────────────┐
│         Adapter Layer (疎結合)              │
│  ┌──────────────┐  ┌──────────────┐  ┌────┐│
│  │ DB Adapters  │  │ Calculators  │  │Noti││
│  │ - PostgreSQL │  │ - Pandas     │  │fier││
│  │ - MySQL      │  │ - NumPy      │  │    ││
│  │ - (拡張可能)│  │ - (拡張可能) │  │    ││
│  └──────────────┘  └──────────────┘  └────┘│
└─────────────────────────────────────────────┘
```

## クイックスタート

### 前提条件

- Python 3.11+
- Docker / Docker Compose (推奨)
- PostgreSQLデータベース（読み取り権限）
- Microsoft Teams Incoming Webhook URL

### 1. リポジトリクローン

```bash
git clone <repository-url>
cd data-reporting-pipeline
```

### 2. 依存関係インストール

```bash
# 仮想環境作成（推奨）
python -m venv venv
source venv/bin/activate  # Windowsの場合: venv\Scripts\activate

# 依存関係インストール
pip install -r requirements.txt

# 開発依存関係（テスト実行時）
pip install -r requirements-dev.txt
```

### 3. シークレット設定

```bash
# テンプレートをコピー
cp secrets/secrets.yml.example secrets/secrets.yml

# 実際の認証情報を記入
vim secrets/secrets.yml

# 暗号化キー生成
python scripts/generate_encryption_key.py

# 暗号化キーを環境変数に設定
export ENCRYPTION_KEY="生成されたキー"

# シークレット暗号化
python scripts/encrypt_secrets.py

# 平文ファイル削除
rm secrets/secrets.yml
```

詳細は [`secrets/README.md`](secrets/README.md) を参照。

### 4. パイプライン実行

```bash
# ドライラン（通知を実際に送信しない）
python src/main.py --dry-run

# 本番実行
python src/main.py

# デバッグモード
python src/main.py --debug
```

### 5. Dockerで実行（推奨）

```bash
# .envファイル作成
echo "ENCRYPTION_KEY=your-key" > .env

# Docker Composeで起動（バックグラウンド）
docker-compose up -d

# ログ確認
docker-compose logs -f reporter

# 手動実行
docker-compose exec reporter python src/main.py
```

## プロジェクト構造

```
data-reporting-pipeline/
├── src/
│   ├── core/                      # コアロジック
│   │   ├── pipeline.py            # パイプライン実行エンジン
│   │   └── config_loader.py       # 設定ローダー
│   ├── adapters/                  # アダプターパターン
│   │   ├── database/              # DBアダプター
│   │   │   ├── base.py
│   │   │   ├── postgresql.py
│   │   │   └── factory.py
│   │   ├── calculator/            # 計算エンジン
│   │   │   ├── base.py
│   │   │   ├── pandas_calculator.py
│   │   │   └── factory.py
│   │   └── notifier/              # 通知アダプター
│   │       ├── base.py
│   │       ├── teams_notifier.py
│   │       └── factory.py
│   ├── services/                  # ビジネスロジック
│   │   ├── query_service.py       # クエリサービス
│   │   ├── calculation_service.py # 計算サービス
│   │   └── notification_service.py# 通知サービス
│   ├── utils/                     # ユーティリティ
│   │   ├── secrets_manager.py     # シークレット管理
│   │   └── logger.py              # ロギング
│   └── main.py                    # メインエントリーポイント
├── config/
│   ├── pipeline.yml               # パイプライン定義
│   └── queries/                   # SQL定義
├── secrets/
│   ├── secrets.yml.example        # シークレットテンプレート
│   └── secrets.enc.yml            # 暗号化されたシークレット
├── tests/
│   ├── unit/                      # ユニットテスト
│   └── integration/               # 統合テスト
├── scripts/                       # ユーティリティスクリプト
├── docs/                          # ドキュメント
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 主要機能

### 複数DB並列クエリ

```yaml
# config/pipeline.yml
databases:
  - id: postgres1
    type: postgresql
  - id: postgres2
    type: postgresql

queries:
  - name: db1_metrics
    database_id: postgres1
    query: "SELECT * FROM sensor_readings WHERE ..."
  - name: db2_metrics
    database_id: postgres2
    query: "SELECT * FROM metrics WHERE ..."

query_max_workers: 2  # 並列実行
```

### 統計計算

```yaml
calculations:
  - name: sensor_statistics
    dataframe: db1_metrics
    calculator: pandas_calc
    columns: [temperature, humidity, pressure]
    calculate_percentiles: true
    time_series_analysis: true
    rolling_window_days: 3
```

### Teams通知

Microsoft Teams MessageCard形式で自動送信:

```
📊 データレポート
実行日時: 2024-01-15 09:00:00

サマリー
- 取得行数: 1,234行
- 実行時間: 5.2秒

センサー統計
- temperature
  平均: 24.5°C
  最大: 28.3°C
  最小: 20.1°C
```

## スケジューリング

### Docker Compose（推奨）

```yaml
# docker-compose.yml
command: |
  echo '0 9 * * * cd /app && python src/main.py' > /etc/cron.d/reporter-cron &&
  crontab /etc/cron.d/reporter-cron &&
  cron -f
```

毎日9時に自動実行。

### systemd（Linux環境）

```bash
# タイマー有効化
sudo systemctl enable data-reporter.timer
sudo systemctl start data-reporter.timer
```

詳細は [`config/systemd/README.md`](config/systemd/README.md) を参照。

## テスト

### ユニットテスト

```bash
pytest tests/unit -v --cov=src
```

### 統合テスト

```bash
# テスト環境起動
docker-compose -f docker-compose.multi-db.yml up -d

# テスト実行
pytest tests/integration -v

# または自動化スクリプト
./scripts/run_tests.sh
```

## ドキュメント

- 📖 [本番デプロイ手順](docs/deployment.md)
- 🔧 [新しいデータベース追加方法](docs/adding_database.md)
- 🧮 [カスタム計算ロジック追加方法](docs/adding_calculator.md)
- 🐛 [トラブルシューティング](docs/troubleshooting.md)
- 🔐 [シークレット管理ガイド](secrets/README.md)

## セキュリティ

### ベストプラクティス

✅ **読み取り専用DBユーザー使用**
```sql
CREATE USER readonly_reporter WITH PASSWORD 'secure_password';
GRANT CONNECT ON DATABASE your_database TO readonly_reporter;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO readonly_reporter;
```

✅ **シークレット暗号化**
- DB認証情報、Webhook URLを暗号化保存
- 暗号化キーは環境変数で管理

✅ **最小権限の原則**
- 必要最小限の権限のみ付与
- テーブル単位でSELECT権限を制限可能

✅ **定期的な認証情報ローテーション**
```bash
python scripts/rotate_credentials.py
```

## パフォーマンス最適化

### ベンチマーク

```bash
# 最適なワーカー数を測定
python scripts/benchmark_worker_count.py --workers 1,2,3,5
```

### チューニング

- **インデックス作成**: タイムスタンプ、ID等にインデックス
- **並列ワーカー数**: DB数に応じて2-5推奨
- **チャンク処理**: 大量データは分割処理

## 拡張性

### 新しいデータベース追加

1. アダプター実装: `src/adapters/database/mysql.py`
2. ファクトリ登録: `factory.py`
3. シークレット追加: `secrets/secrets.yml`
4. パイプライン設定: `config/pipeline.yml`

詳細は [データベース追加ガイド](docs/adding_database.md) を参照。

### カスタム計算ロジック追加

1. 計算アダプター実装: `src/adapters/calculator/anomaly_detector.py`
2. ファクトリ登録
3. パイプライン設定

詳細は [計算ロジック追加ガイド](docs/adding_calculator.md) を参照。

## トラブルシューティング

よくある問題:

- **DB接続エラー**: [トラブルシューティング](docs/troubleshooting.md#データベース接続の問題)
- **暗号化エラー**: [トラブルシューティング](docs/troubleshooting.md#暗号化シークレットの問題)
- **Teams通知失敗**: [トラブルシューティング](docs/troubleshooting.md#通知送信の問題)

## ライセンス

[ライセンス情報]

## サポート

- **Issues**: [GitHub Issues](https://github.com/your-org/data-reporting-pipeline/issues)
- **社内サポート**: インフラチーム / DBチーム / セキュリティチーム

## 貢献

プルリクエスト歓迎！

1. フォーク
2. フィーチャーブランチ作成: `git checkout -b feature/amazing-feature`
3. コミット: `git commit -m 'Add amazing feature'`
4. プッシュ: `git push origin feature/amazing-feature`
5. プルリクエスト作成

## 変更履歴

### v1.0.0 (2024-01-15)
- 初回リリース
- PostgreSQL対応
- Teams通知対応
- 並列クエリ・計算実行
- シークレット暗号化管理
- Docker/systemdスケジューリング対応
