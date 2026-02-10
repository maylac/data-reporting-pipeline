"""
PostgreSQLデータベースアダプター

psycopg2を使用したPostgreSQL接続実装。
コネクションプール、リトライロジック、ヘルスチェック機能を提供します。
"""

import time
import logging
from typing import Dict, Any, Optional
import pandas as pd
import psycopg2
from psycopg2 import pool, sql
from psycopg2.extras import RealDictCursor

from .base import DatabaseAdapter, QueryExecutionError, ConnectionError as DBConnectionError

logger = logging.getLogger(__name__)


class PostgreSQLAdapter(DatabaseAdapter):
    """PostgreSQLアダプター実装"""

    def __init__(self):
        """初期化"""
        self.pool: Optional[pool.SimpleConnectionPool] = None
        self.config: Dict[str, Any] = {}

    def connect(
        self,
        config: Dict[str, Any],
        min_conn: int = 1,
        max_conn: int = 5,
        max_retries: int = 3,
        retry_delay: float = 1.0
    ) -> None:
        """PostgreSQLに接続してコネクションプールを作成

        Args:
            config: 接続設定辞書
            min_conn: 最小接続数
            max_conn: 最大接続数
            max_retries: 最大リトライ回数
            retry_delay: リトライ間隔（秒、指数バックオフ適用）

        Raises:
            DBConnectionError: 接続に失敗した場合
        """
        self.config = config

        # 必須パラメータ確認
        required_keys = ['host', 'port', 'database', 'user', 'password']
        missing_keys = [key for key in required_keys if key not in config]

        if missing_keys:
            raise ValueError(f"必須パラメータが不足しています: {missing_keys}")

        # リトライロジック付き接続
        last_exception = None

        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    f"PostgreSQL接続中 ({attempt}/{max_retries}): "
                    f"{config['user']}@{config['host']}:{config['port']}/{config['database']}"
                )

                # コネクションプール作成
                self.pool = pool.SimpleConnectionPool(
                    min_conn,
                    max_conn,
                    host=config['host'],
                    port=config['port'],
                    database=config['database'],
                    user=config['user'],
                    password=config['password'],
                    # SSL設定（オプション）
                    sslmode=config.get('sslmode', 'prefer'),
                    # 接続タイムアウト（秒）
                    connect_timeout=config.get('connect_timeout', 10),
                )

                # ヘルスチェック
                if not self.health_check():
                    raise DBConnectionError("接続は成功しましたがヘルスチェックに失敗しました")

                logger.info(
                    f"✓ PostgreSQL接続成功: {config['host']}:{config['port']}/{config['database']}"
                )
                return

            except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
                last_exception = e
                logger.warning(
                    f"✗ PostgreSQL接続失敗 (試行 {attempt}/{max_retries}): {e}"
                )

                if attempt < max_retries:
                    # 指数バックオフ
                    delay = retry_delay * (2 ** (attempt - 1))
                    logger.info(f"  {delay:.1f}秒後に再試行します...")
                    time.sleep(delay)

        # 全リトライ失敗
        error_msg = (
            f"PostgreSQL接続に{max_retries}回失敗しました: "
            f"{config['host']}:{config['port']}/{config['database']}"
        )
        logger.error(f"✗ {error_msg}")
        raise DBConnectionError(error_msg) from last_exception

    def execute_query(self, query: str, params: Dict[str, Any] = None) -> pd.DataFrame:
        """SQLクエリを実行してDataFrameを返す

        Args:
            query: 実行するSQLクエリ（パラメータ化推奨）
            params: クエリパラメータ（%(name)s 形式のプレースホルダー）

        Returns:
            pd.DataFrame: クエリ結果

        Raises:
            QueryExecutionError: クエリ実行に失敗した場合
        """
        if not self.pool:
            raise DBConnectionError("データベースに接続されていません。connect()を先に呼び出してください")

        conn = None
        start_time = time.time()

        try:
            # コネクションプールから接続取得
            conn = self.pool.getconn()

            # pandas.read_sql_query でクエリ実行
            df = pd.read_sql_query(
                query,
                conn,
                params=params
            )

            execution_time = time.time() - start_time
            logger.info(
                f"✓ クエリ実行成功: {len(df)}行取得 ({execution_time:.2f}秒)"
            )
            logger.debug(f"  クエリ: {query[:100]}...")

            return df

        except psycopg2.Error as e:
            execution_time = time.time() - start_time
            logger.error(
                f"✗ クエリ実行エラー ({execution_time:.2f}秒): {e}"
            )
            logger.error(f"  クエリ: {query}")
            logger.error(f"  パラメータ: {params}")

            raise QueryExecutionError(f"クエリ実行に失敗しました: {e}") from e

        finally:
            # コネクションプールに接続を返却
            if conn:
                self.pool.putconn(conn)

    def health_check(self) -> bool:
        """データベース接続のヘルスチェック

        簡単なSELECT 1クエリを実行して接続を確認します。

        Returns:
            bool: 接続が正常な場合True、異常な場合False
        """
        if not self.pool:
            logger.warning("ヘルスチェック: プールが初期化されていません")
            return False

        conn = None

        try:
            conn = self.pool.getconn()
            cursor = conn.cursor()

            # 簡単なクエリ実行
            cursor.execute("SELECT 1")
            result = cursor.fetchone()

            cursor.close()

            if result and result[0] == 1:
                logger.debug("✓ ヘルスチェック成功")
                return True
            else:
                logger.warning("✗ ヘルスチェック失敗: 予期しない結果")
                return False

        except psycopg2.Error as e:
            logger.warning(f"✗ ヘルスチェック失敗: {e}")
            return False

        finally:
            if conn:
                self.pool.putconn(conn)

    def close(self) -> None:
        """コネクションプールをクローズ

        全ての接続を閉じてリソースを解放します。
        """
        if self.pool:
            try:
                self.pool.closeall()
                logger.info("✓ PostgreSQL接続をクローズしました")
            except Exception as e:
                logger.error(f"✗ 接続クローズエラー: {e}")
            finally:
                self.pool = None

    def get_connection_info(self) -> Dict[str, Any]:
        """接続情報を取得（ログ用、パスワード除外）

        Returns:
            Dict[str, Any]: 接続情報
        """
        if not self.config:
            return {}

        # パスワードを除外した接続情報
        info = {
            'type': 'postgresql',
            'host': self.config.get('host'),
            'port': self.config.get('port'),
            'database': self.config.get('database'),
            'user': self.config.get('user'),
            'sslmode': self.config.get('sslmode', 'prefer'),
        }

        return info

    def __enter__(self):
        """コンテキストマネージャー: with文サポート"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """コンテキストマネージャー: 自動クローズ"""
        self.close()

    def __del__(self):
        """デストラクタ: 確実にクローズ"""
        if self.pool:
            self.close()
