"""
PostgreSQLアダプターのユニットテスト
"""

import pytest
import pandas as pd
from unittest.mock import Mock, MagicMock, patch
import psycopg2

from src.adapters.database.postgresql import PostgreSQLAdapter
from src.adapters.database.base import QueryExecutionError, ConnectionError as DBConnectionError


class TestPostgreSQLAdapter:
    """PostgreSQLAdapterクラスのテスト"""

    @pytest.fixture
    def adapter(self):
        """アダプターインスタンス"""
        return PostgreSQLAdapter()

    @pytest.fixture
    def db_config(self):
        """テスト用DB設定"""
        return {
            'host': 'localhost',
            'port': 5432,
            'database': 'testdb',
            'user': 'testuser',
            'password': 'testpass'
        }

    def test_init(self, adapter):
        """初期化テスト"""
        assert adapter.pool is None
        assert adapter.config == {}

    def test_connect_missing_required_params(self, adapter):
        """必須パラメータが不足している場合エラー"""
        incomplete_config = {'host': 'localhost'}

        with pytest.raises(ValueError, match="必須パラメータが不足しています"):
            adapter.connect(incomplete_config)

    @patch('src.adapters.database.postgresql.pool.SimpleConnectionPool')
    def test_connect_success(self, mock_pool_class, adapter, db_config):
        """接続成功"""
        # モックプール
        mock_pool = MagicMock()
        mock_pool_class.return_value = mock_pool

        # モック接続（ヘルスチェック用）
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_conn.cursor.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn

        # 接続
        adapter.connect(db_config, max_retries=1)

        # アサーション
        assert adapter.pool == mock_pool
        assert adapter.config == db_config
        mock_pool_class.assert_called_once()

    @patch('src.adapters.database.postgresql.pool.SimpleConnectionPool')
    def test_connect_retry_on_failure(self, mock_pool_class, adapter, db_config):
        """接続失敗時のリトライ"""
        # 最初の2回は失敗、3回目で成功
        mock_pool = MagicMock()
        mock_pool_class.side_effect = [
            psycopg2.OperationalError("Connection refused"),
            psycopg2.OperationalError("Connection refused"),
            mock_pool
        ]

        # モック接続（ヘルスチェック用）
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_conn.cursor.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn

        # 接続（3回リトライ）
        adapter.connect(db_config, max_retries=3, retry_delay=0.01)

        # アサーション
        assert adapter.pool == mock_pool
        assert mock_pool_class.call_count == 3

    @patch('src.adapters.database.postgresql.pool.SimpleConnectionPool')
    def test_connect_max_retries_exceeded(self, mock_pool_class, adapter, db_config):
        """最大リトライ回数を超えた場合エラー"""
        mock_pool_class.side_effect = psycopg2.OperationalError("Connection refused")

        with pytest.raises(DBConnectionError, match="PostgreSQL接続に.*回失敗しました"):
            adapter.connect(db_config, max_retries=2, retry_delay=0.01)

    @patch('src.adapters.database.postgresql.pd.read_sql_query')
    def test_execute_query_success(self, mock_read_sql, adapter):
        """クエリ実行成功"""
        # モックプール設定
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.getconn.return_value = mock_conn
        adapter.pool = mock_pool

        # モックDataFrame
        expected_df = pd.DataFrame({'col1': [1, 2, 3]})
        mock_read_sql.return_value = expected_df

        # クエリ実行
        query = "SELECT * FROM test_table"
        result = adapter.execute_query(query)

        # アサーション
        pd.testing.assert_frame_equal(result, expected_df)
        mock_read_sql.assert_called_once_with(query, mock_conn, params=None)
        mock_pool.putconn.assert_called_once_with(mock_conn)

    def test_execute_query_without_connection(self, adapter):
        """接続なしでクエリ実行するとエラー"""
        with pytest.raises(DBConnectionError, match="データベースに接続されていません"):
            adapter.execute_query("SELECT 1")

    @patch('src.adapters.database.postgresql.pd.read_sql_query')
    def test_execute_query_with_params(self, mock_read_sql, adapter):
        """パラメータ付きクエリ実行"""
        # モックプール設定
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.getconn.return_value = mock_conn
        adapter.pool = mock_pool

        # モックDataFrame
        expected_df = pd.DataFrame({'col1': [1]})
        mock_read_sql.return_value = expected_df

        # クエリ実行
        query = "SELECT * FROM test WHERE id = %(id)s"
        params = {'id': 123}
        result = adapter.execute_query(query, params)

        # アサーション
        mock_read_sql.assert_called_once_with(query, mock_conn, params=params)

    @patch('src.adapters.database.postgresql.pd.read_sql_query')
    def test_execute_query_error(self, mock_read_sql, adapter):
        """クエリ実行エラー"""
        # モックプール設定
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_pool.getconn.return_value = mock_conn
        adapter.pool = mock_pool

        # クエリエラー
        mock_read_sql.side_effect = psycopg2.ProgrammingError("Syntax error")

        # クエリ実行
        with pytest.raises(QueryExecutionError, match="クエリ実行に失敗しました"):
            adapter.execute_query("INVALID SQL")

        # 接続は返却される
        mock_pool.putconn.assert_called_once_with(mock_conn)

    def test_health_check_without_pool(self, adapter):
        """プールなしでヘルスチェック"""
        result = adapter.health_check()
        assert result is False

    def test_health_check_success(self, adapter):
        """ヘルスチェック成功"""
        # モックプール設定
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1,)
        mock_conn.cursor.return_value = mock_cursor
        mock_pool.getconn.return_value = mock_conn
        adapter.pool = mock_pool

        # ヘルスチェック
        result = adapter.health_check()

        # アサーション
        assert result is True
        mock_cursor.execute.assert_called_once_with("SELECT 1")

    def test_health_check_failure(self, adapter):
        """ヘルスチェック失敗"""
        # モックプール設定
        mock_pool = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.side_effect = psycopg2.OperationalError("Connection lost")
        mock_pool.getconn.return_value = mock_conn
        adapter.pool = mock_pool

        # ヘルスチェック
        result = adapter.health_check()

        # アサーション
        assert result is False

    def test_close(self, adapter):
        """クローズ"""
        # モックプール設定
        mock_pool = MagicMock()
        adapter.pool = mock_pool

        # クローズ
        adapter.close()

        # アサーション
        mock_pool.closeall.assert_called_once()
        assert adapter.pool is None

    def test_close_without_pool(self, adapter):
        """プールなしでクローズ（エラーなし）"""
        adapter.close()  # エラーが発生しないこと

    def test_get_connection_info(self, adapter, db_config):
        """接続情報取得（パスワード除外）"""
        adapter.config = db_config

        info = adapter.get_connection_info()

        assert info['type'] == 'postgresql'
        assert info['host'] == 'localhost'
        assert info['port'] == 5432
        assert info['database'] == 'testdb'
        assert info['user'] == 'testuser'
        assert 'password' not in info  # パスワードは含まれない

    def test_context_manager(self, adapter):
        """コンテキストマネージャー"""
        mock_pool = MagicMock()
        adapter.pool = mock_pool

        with adapter as ctx:
            assert ctx == adapter

        # クローズが呼ばれる
        mock_pool.closeall.assert_called_once()
