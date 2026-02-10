"""
データベースファクトリのユニットテスト
"""

import pytest

from src.adapters.database.factory import DatabaseFactory
from src.adapters.database.base import DatabaseAdapter
from src.adapters.database.postgresql import PostgreSQLAdapter


class TestDatabaseFactory:
    """DatabaseFactoryクラスのテスト"""

    def test_create_postgresql_adapter(self):
        """PostgreSQLアダプター生成"""
        adapter = DatabaseFactory.create('postgresql')
        assert isinstance(adapter, PostgreSQLAdapter)

    def test_create_postgres_alias(self):
        """postgresエイリアスでも生成可能"""
        adapter = DatabaseFactory.create('postgres')
        assert isinstance(adapter, PostgreSQLAdapter)

    def test_create_case_insensitive(self):
        """大文字小文字を区別しない"""
        adapter1 = DatabaseFactory.create('POSTGRESQL')
        adapter2 = DatabaseFactory.create('PostgreSQL')
        adapter3 = DatabaseFactory.create('postgresql')

        assert isinstance(adapter1, PostgreSQLAdapter)
        assert isinstance(adapter2, PostgreSQLAdapter)
        assert isinstance(adapter3, PostgreSQLAdapter)

    def test_create_unsupported_type_raises_error(self):
        """サポートされていないDB種別でエラー"""
        with pytest.raises(ValueError, match="サポートされていないデータベース種別です"):
            DatabaseFactory.create('oracle')

    def test_list_supported_types(self):
        """サポートされているDB種別一覧"""
        types = DatabaseFactory.list_supported_types()

        assert 'postgresql' in types
        assert 'postgres' in types
        assert isinstance(types, list)

    def test_register_custom_adapter(self):
        """カスタムアダプター登録"""
        # カスタムアダプタークラス
        class CustomAdapter(DatabaseAdapter):
            def connect(self, config):
                pass

            def execute_query(self, query, params=None):
                pass

            def health_check(self):
                return True

            def close(self):
                pass

            def get_connection_info(self):
                return {}

        # 登録
        DatabaseFactory.register_adapter('custom', CustomAdapter)

        # 生成確認
        adapter = DatabaseFactory.create('custom')
        assert isinstance(adapter, CustomAdapter)

        # サポートリストに含まれる
        assert 'custom' in DatabaseFactory.list_supported_types()

    def test_register_non_adapter_class_raises_error(self):
        """DatabaseAdapterを継承していないクラスは登録不可"""
        class NotAnAdapter:
            pass

        with pytest.raises(TypeError, match="DatabaseAdapterを継承している必要があります"):
            DatabaseFactory.register_adapter('invalid', NotAnAdapter)
