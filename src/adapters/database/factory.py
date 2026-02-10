"""
データベースアダプターファクトリ

設定に基づいて適切なデータベースアダプターインスタンスを生成します。
"""

import logging
from typing import Dict, Type

from .base import DatabaseAdapter
from .postgresql import PostgreSQLAdapter

logger = logging.getLogger(__name__)


class DatabaseFactory:
    """データベースアダプターファクトリ

    ファクトリパターンを使用して、DB種別に応じたアダプターを生成します。
    """

    # 登録されているアダプター
    _adapters: Dict[str, Type[DatabaseAdapter]] = {
        'postgresql': PostgreSQLAdapter,
        'postgres': PostgreSQLAdapter,  # エイリアス
        # 将来の拡張:
        # 'mysql': MySQLAdapter,
        # 'bigquery': BigQueryAdapter,
        # 'snowflake': SnowflakeAdapter,
    }

    @classmethod
    def create(cls, db_type: str) -> DatabaseAdapter:
        """データベースアダプターを生成

        Args:
            db_type: データベース種別 ('postgresql', 'mysql', 等)

        Returns:
            DatabaseAdapter: データベースアダプター instance

        Raises:
            ValueError: サポートされていないDB種別の場合

        Example:
            >>> factory = DatabaseFactory()
            >>> adapter = factory.create('postgresql')
            >>> adapter.connect({...})
        """
        # 小文字に正規化
        db_type_normalized = db_type.lower().strip()

        # アダプタークラスを取得
        adapter_class = cls._adapters.get(db_type_normalized)

        if not adapter_class:
            supported_types = ', '.join(cls._adapters.keys())
            raise ValueError(
                f"サポートされていないデータベース種別です: {db_type}\n"
                f"サポート種別: {supported_types}"
            )

        # インスタンス生成
        logger.debug(f"データベースアダプター生成: {db_type} -> {adapter_class.__name__}")
        return adapter_class()

    @classmethod
    def register_adapter(cls, db_type: str, adapter_class: Type[DatabaseAdapter]) -> None:
        """新しいアダプターを登録

        カスタムアダプターを追加する場合に使用します。

        Args:
            db_type: データベース種別名
            adapter_class: DatabaseAdapterを継承したクラス

        Example:
            >>> class MyCustomAdapter(DatabaseAdapter):
            ...     pass
            >>> DatabaseFactory.register_adapter('custom', MyCustomAdapter)
        """
        if not issubclass(adapter_class, DatabaseAdapter):
            raise TypeError(
                f"adapter_classはDatabaseAdapterを継承している必要があります: {adapter_class}"
            )

        db_type_normalized = db_type.lower().strip()
        cls._adapters[db_type_normalized] = adapter_class
        logger.info(f"✓ アダプター登録: {db_type} -> {adapter_class.__name__}")

    @classmethod
    def list_supported_types(cls) -> list[str]:
        """サポートされているDB種別一覧を取得

        Returns:
            list[str]: サポートされているDB種別のリスト
        """
        return sorted(cls._adapters.keys())
