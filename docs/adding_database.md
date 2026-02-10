# 新しいデータベースを追加する方法

このガイドでは、既存のパイプラインに新しいデータベースを追加する手順を説明します。

## サポートされているデータベース

現在サポート:
- PostgreSQL ✅
- MySQL（アダプター実装済み、テスト必要）

将来サポート予定:
- SQL Server
- BigQuery
- Snowflake

## 追加手順

### ステップ1: データベースアダプター確認

#### PostgreSQL の場合（既にサポート済み）

既存のPostgreSQLアダプターを使用できます。ステップ2へ進んでください。

#### MySQL の場合

MySQLアダプターを作成します（または既存のものを使用）:

**src/adapters/database/mysql.py**:

```python
"""MySQLアダプター"""

from typing import Dict, Any
import pandas as pd
import pymysql
from pymysql import pool

from src.adapters.database.base import DatabaseAdapter
import logging

logger = logging.getLogger(__name__)


class MySQLAdapter(DatabaseAdapter):
    """MySQL実装"""

    def __init__(self):
        self.pool = None

    def connect(
        self,
        config: Dict[str, Any],
        min_conn: int = 1,
        max_conn: int = 5,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ) -> None:
        """MySQL接続プール作成"""
        import time

        for attempt in range(1, max_retries + 1):
            try:
                self.pool = pool.ConnectionPool(
                    pool_name='mysql_pool',
                    pool_size=max_conn,
                    host=config['host'],
                    port=config.get('port', 3306),
                    database=config['database'],
                    user=config['user'],
                    password=config['password'],
                    charset='utf8mb4'
                )
                logger.info(f"MySQL connection pool created: {config['host']}")
                return

            except Exception as e:
                if attempt < max_retries:
                    delay = retry_delay * (2 ** (attempt - 1))
                    logger.warning(
                        f"MySQL connection failed (attempt {attempt}/{max_retries}), "
                        f"retrying in {delay}s: {e}"
                    )
                    time.sleep(delay)
                else:
                    logger.error(f"MySQL connection failed after {max_retries} attempts: {e}")
                    raise

    def execute_query(
        self,
        query: str,
        params: Dict[str, Any] = None
    ) -> pd.DataFrame:
        """クエリ実行"""
        connection = self.pool.get_connection()
        
        try:
            # パラメータ形式変換（%(name)s → %s）
            if params:
                # PyMySQLは%s形式を使用
                df = pd.read_sql_query(query, connection, params=list(params.values()))
            else:
                df = pd.read_sql_query(query, connection)
            
            logger.info(f"Query executed successfully: {len(df)} rows")
            return df

        except Exception as e:
            logger.error(f"Query execution failed: {e}")
            raise

        finally:
            connection.close()

    def health_check(self) -> bool:
        """ヘルスチェック"""
        if not self.pool:
            return False

        try:
            connection = self.pool.get_connection()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            connection.close()
            return True

        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    def close(self) -> None:
        """接続クローズ"""
        if self.pool:
            # PyMySQLのConnectionPoolは明示的なclose不要
            self.pool = None
            logger.info("MySQL connection pool closed")
```

#### ファクトリに登録

**src/adapters/database/factory.py** を編集:

```python
from src.adapters.database.mysql import MySQLAdapter

class DatabaseFactory:
    _adapters = {
        'postgresql': PostgreSQLAdapter,
        'mysql': MySQLAdapter,  # ← 追加
    }
```

### ステップ2: シークレットに認証情報追加

**secrets/secrets.yml** を編集（または新規作成）:

```yaml
databases:
  # 既存のPostgreSQL
  postgres1:
    host: "existing-host"
    port: 5432
    database: "existing-db"
    user: "existing-user"
    password: "existing-password"

  # 新しいMySQL（追加）
  mysql1:
    host: "mysql-host.example.com"
    port: 3306
    database: "new_mysql_db"
    user: "readonly_user"
    password: "mysql_password"
```

シークレットを再暗号化:

```bash
python scripts/encrypt_secrets.py
```

### ステップ3: パイプライン設定に追加

**config/pipeline.yml** を編集:

```yaml
databases:
  - id: postgres1
    type: postgresql

  - id: mysql1        # ← 追加
    type: mysql       # ← アダプタータイプ

queries:
  # 既存のPostgreSQLクエリ
  - name: db1_daily_metrics
    database_id: postgres1
    query: |
      SELECT * FROM sensor_readings
      WHERE timestamp >= CURRENT_DATE - INTERVAL '1 day'

  # 新しいMySQLクエリ（追加）
  - name: mysql_metrics
    database_id: mysql1
    query: |
      SELECT * FROM metrics
      WHERE timestamp >= DATE_SUB(CURDATE(), INTERVAL 1 DAY)

calculations:
  # 既存の計算
  - name: sensor_statistics
    dataframe: db1_daily_metrics
    calculator: pandas_calc
    columns: [temperature, humidity]

  # MySQLデータの計算（追加）
  - name: mysql_statistics
    dataframe: mysql_metrics
    calculator: pandas_calc
    columns: [value]
```

### ステップ4: ユニットテスト作成

**tests/unit/adapters/test_mysql_adapter.py**:

```python
import pytest
from unittest.mock import Mock, patch
import pandas as pd

from src.adapters.database.mysql import MySQLAdapter


class TestMySQLAdapter:
    def test_connect(self):
        """MySQL接続テスト"""
        adapter = MySQLAdapter()
        
        config = {
            'host': 'localhost',
            'port': 3306,
            'database': 'testdb',
            'user': 'testuser',
            'password': 'testpass'
        }
        
        with patch('pymysql.pool.ConnectionPool') as mock_pool:
            adapter.connect(config)
            assert adapter.pool is not None

    def test_execute_query(self):
        """クエリ実行テスト"""
        adapter = MySQLAdapter()
        
        # モックセットアップ
        mock_connection = Mock()
        mock_pool = Mock()
        mock_pool.get_connection.return_value = mock_connection
        adapter.pool = mock_pool
        
        with patch('pandas.read_sql_query') as mock_read_sql:
            mock_read_sql.return_value = pd.DataFrame({'id': [1, 2, 3]})
            
            result = adapter.execute_query("SELECT * FROM test")
            
            assert not result.empty
            assert len(result) == 3
```

### ステップ5: 統合テスト

**docker-compose.test.yml** にMySQLコンテナ追加:

```yaml
services:
  postgres1:
    # ... 既存のPostgreSQL設定

  mysql1:
    image: mysql:8.0
    container_name: data-reporter-mysql1
    environment:
      MYSQL_ROOT_PASSWORD: rootpass
      MYSQL_DATABASE: testdb
      MYSQL_USER: testuser
      MYSQL_PASSWORD: testpass
    ports:
      - "3306:3306"
    volumes:
      - ./tests/fixtures/init_mysql.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD", "mysqladmin", "ping", "-h", "localhost"]
      interval: 5s
      timeout: 5s
      retries: 5
    networks:
      - test_network
```

テストフィクスチャ作成:

**tests/fixtures/init_mysql.sql**:

```sql
CREATE TABLE IF NOT EXISTS metrics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    value DECIMAL(12,4),
    INDEX idx_timestamp (timestamp),
    INDEX idx_metric_name (metric_name)
);

INSERT INTO metrics (timestamp, metric_name, value) VALUES
    ('2024-01-01 00:00:00', 'cpu_usage', 45.2),
    ('2024-01-01 01:00:00', 'cpu_usage', 52.8),
    ('2024-01-01 02:00:00', 'cpu_usage', 38.5);
```

### ステップ6: 動作確認

```bash
# ユニットテスト実行
pytest tests/unit/adapters/test_mysql_adapter.py -v

# 統合テスト実行
docker-compose -f docker-compose.test.yml up -d
pytest tests/integration -v

# 本番テスト（ドライラン）
python src/main.py --dry-run --debug
```

### ステップ7: 本番デプロイ

```bash
# シークレット再暗号化（既に実施済み）
# python scripts/encrypt_secrets.py

# Docker Composeで再デプロイ
docker-compose down
docker-compose up -d

# ログ確認
docker-compose logs -f reporter
```

## トラブルシューティング

### MySQL接続エラー

```bash
# MySQL接続テスト
docker-compose exec reporter python -c "
import pymysql
conn = pymysql.connect(
    host='your-mysql-host',
    port=3306,
    database='your-db',
    user='readonly_user',
    password='your-password'
)
print('Connection OK')
"
```

### クエリ構文エラー

MySQLとPostgreSQLの構文差異に注意:

| 機能 | PostgreSQL | MySQL |
|-----|------------|-------|
| 日付減算 | `CURRENT_DATE - INTERVAL '1 day'` | `DATE_SUB(CURDATE(), INTERVAL 1 DAY)` |
| 文字列連結 | `||` | `CONCAT()` |
| LIMIT/OFFSET | `LIMIT 10 OFFSET 20` | `LIMIT 20, 10` |

## チェックリスト

- [ ] データベースアダプター実装（または確認）
- [ ] ファクトリに登録
- [ ] secrets.yml に認証情報追加
- [ ] シークレット再暗号化
- [ ] pipeline.yml にDB定義追加
- [ ] クエリ追加・構文確認
- [ ] 計算設定追加
- [ ] ユニットテスト作成・実行
- [ ] 統合テスト実行
- [ ] ドライランで動作確認
- [ ] 本番デプロイ
- [ ] Teamsでレポート受信確認

## 参考資料

- [PostgreSQLアダプター実装](../src/adapters/database/postgresql.py)
- [データベースアダプター基底クラス](../src/adapters/database/base.py)
- [統合テスト例](../tests/integration/test_multi_db_query.py)
