"""
データベースアダプター抽象基底クラス

全てのデータベース実装の共通インターフェースを定義します。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
import pandas as pd


class DatabaseAdapter(ABC):
    """データベースアダプター抽象基底クラス

    新しいデータベース種別（MySQL, BigQuery等）を追加する場合は、
    このクラスを継承して実装します。
    """

    @abstractmethod
    def connect(self, config: Dict[str, Any]) -> None:
        """データベースに接続

        Args:
            config: 接続設定辞書
                例: {
                    'host': 'localhost',
                    'port': 5432,
                    'database': 'mydb',
                    'user': 'myuser',
                    'password': 'mypassword'
                }

        Raises:
            ConnectionError: 接続に失敗した場合
        """
        pass

    @abstractmethod
    def execute_query(self, query: str, params: Dict[str, Any] = None) -> pd.DataFrame:
        """SQLクエリを実行してDataFrameを返す

        Args:
            query: 実行するSQLクエリ
            params: クエリパラメータ（プレースホルダー置換用）

        Returns:
            pd.DataFrame: クエリ結果

        Raises:
            QueryExecutionError: クエリ実行に失敗した場合
        """
        pass

    @abstractmethod
    def health_check(self) -> bool:
        """データベース接続のヘルスチェック

        Returns:
            bool: 接続が正常な場合True、異常な場合False
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """データベース接続をクローズ

        リソースのクリーンアップを行います。
        """
        pass

    @abstractmethod
    def get_connection_info(self) -> Dict[str, Any]:
        """接続情報を取得（ログ用、パスワード除外）

        Returns:
            Dict[str, Any]: 接続情報（ホスト、ポート、データベース名等）
        """
        pass


class QueryExecutionError(Exception):
    """クエリ実行エラー"""
    pass


class ConnectionError(Exception):
    """データベース接続エラー"""
    pass
