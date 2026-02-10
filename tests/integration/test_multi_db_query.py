"""
複数DB並列クエリ統合テスト

docker-compose.multi-db.ymlで起動した複数のPostgreSQLデータベースに対して
並列クエリを実行するテストです。
"""

import pytest
import pandas as pd

from src.services.query_service import QueryService


@pytest.fixture(scope="module")
def db_configs():
    """テスト用DB設定"""
    return [
        {
            'id': 'postgres1',
            'type': 'postgresql',
            'connection': {
                'host': 'localhost',
                'port': 5432,
                'database': 'testdb1',
                'user': 'testuser1',
                'password': 'testpass1'
            }
        },
        {
            'id': 'postgres2',
            'type': 'postgresql',
            'connection': {
                'host': 'localhost',
                'port': 5433,
                'database': 'testdb2',
                'user': 'testuser2',
                'password': 'testpass2'
            }
        }
    ]


@pytest.fixture(scope="module")
def query_service(db_configs):
    """QueryServiceインスタンス"""
    service = QueryService(db_configs)
    yield service
    service.close_all()


class TestMultiDBQuery:
    """複数DB並列クエリテスト"""

    def test_connect_to_multiple_databases(self, query_service):
        """複数DBに接続できる"""
        assert 'postgres1' in query_service.adapters
        assert 'postgres2' in query_service.adapters

    def test_health_check_all(self, query_service):
        """全DBのヘルスチェック"""
        results = query_service.health_check_all()

        assert results['postgres1'] is True
        assert results['postgres2'] is True

    def test_query_single_database(self, query_service):
        """単一DBにクエリ実行"""
        query = "SELECT * FROM sensor_readings LIMIT 5"
        df = query_service.execute_query('postgres1', query)

        assert isinstance(df, pd.DataFrame)
        assert not df.empty
        assert 'sensor_id' in df.columns
        assert 'temperature' in df.columns

    def test_query_parallel_execution(self, query_service):
        """複数DBに並列クエリ実行"""
        query_configs = [
            {
                'name': 'db1_sensors',
                'database_id': 'postgres1',
                'query': 'SELECT * FROM sensor_readings',
                'params': {}
            },
            {
                'name': 'db2_metrics',
                'database_id': 'postgres2',
                'query': 'SELECT * FROM metrics',
                'params': {}
            }
        ]

        results = query_service.execute_parallel_queries(query_configs, max_workers=2)

        # 両方のクエリ結果が返される
        assert 'db1_sensors' in results
        assert 'db2_metrics' in results

        # DataFrameが返される
        assert isinstance(results['db1_sensors'], pd.DataFrame)
        assert isinstance(results['db2_metrics'], pd.DataFrame)

        # データが取得されている
        assert not results['db1_sensors'].empty
        assert not results['db2_metrics'].empty

    def test_query_with_parameters(self, query_service):
        """パラメータ化クエリ実行"""
        query = "SELECT * FROM sensor_readings WHERE sensor_id = %(sensor_id)s"
        params = {'sensor_id': 'sensor_001'}

        df = query_service.execute_query('postgres1', query, params)

        assert not df.empty
        assert all(df['sensor_id'] == 'sensor_001')

    def test_chunked_query(self, query_service):
        """チャンク処理クエリ実行"""
        query = "SELECT * FROM sensor_readings ORDER BY id"

        chunks = list(query_service.execute_chunked_query(
            'postgres1',
            query,
            chunk_size=3
        ))

        # 複数チャンクが返される
        assert len(chunks) > 1

        # 各チャンクはDataFrame
        for chunk in chunks:
            assert isinstance(chunk, pd.DataFrame)
            assert not chunk.empty

        # 全チャンクを結合すると元のデータと一致
        combined_df = pd.concat(chunks, ignore_index=True)
        full_df = query_service.execute_query('postgres1', query)

        assert len(combined_df) == len(full_df)

    def test_get_database_info(self, query_service):
        """DB接続情報取得（パスワード除外確認）"""
        info1 = query_service.get_database_info('postgres1')
        info2 = query_service.get_database_info('postgres2')

        # 接続情報が含まれる
        assert info1['host'] == 'localhost'
        assert info1['database'] == 'testdb1'

        # パスワードは含まれない
        assert 'password' not in info1
        assert 'password' not in info2

    def test_parallel_query_with_one_failure(self, query_service):
        """1つのクエリが失敗しても他は継続"""
        query_configs = [
            {
                'name': 'valid_query',
                'database_id': 'postgres1',
                'query': 'SELECT * FROM sensor_readings',
                'params': {}
            },
            {
                'name': 'invalid_query',
                'database_id': 'postgres1',
                'query': 'SELECT * FROM nonexistent_table',
                'params': {}
            }
        ]

        results = query_service.execute_parallel_queries(query_configs)

        # 成功したクエリの結果は返される
        assert not results['valid_query'].empty

        # 失敗したクエリは空DataFrame
        assert results['invalid_query'].empty
