"""
クエリサービスモジュール

複数データベースに対する並列クエリ実行、チャンク処理などを提供します。
"""

import logging
from typing import Dict, List, Any, Generator
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

from src.adapters.database.factory import DatabaseFactory
from src.adapters.database.base import DatabaseAdapter

logger = logging.getLogger(__name__)


class QueryService:
    """クエリ実行サービス

    複数のデータベースに対して並列にクエリを実行し、
    結果をDataFrameとして返します。
    """

    def __init__(self, db_configs: List[Dict[str, Any]]):
        """
        Args:
            db_configs: データベース設定リスト
                例: [
                    {
                        'id': 'postgres1',
                        'type': 'postgresql',
                        'connection': {...}
                    }
                ]
        """
        self.adapters: Dict[str, DatabaseAdapter] = {}
        self._initialize_adapters(db_configs)

    def _initialize_adapters(self, db_configs: List[Dict[str, Any]]) -> None:
        """データベースアダプターを初期化

        Args:
            db_configs: データベース設定リスト
        """
        logger.info(f"データベースアダプター初期化中: {len(db_configs)} 個")

        for config in db_configs:
            db_id = config['id']
            db_type = config['type']
            connection_config = config['connection']

            try:
                # ファクトリでアダプター生成
                adapter = DatabaseFactory.create(db_type)

                # 接続
                adapter.connect(
                    connection_config,
                    max_conn=config.get('connection_pool_size', 5),
                    max_retries=3
                )

                self.adapters[db_id] = adapter
                logger.info(f"✓ DB接続成功: {db_id} ({db_type})")

            except Exception as e:
                logger.error(f"✗ DB接続失敗: {db_id} ({db_type}) - {e}")
                raise

        logger.info(f"✓ {len(self.adapters)} 個のデータベースに接続しました")

    def execute_query(self, db_id: str, query: str, params: Dict[str, Any] = None) -> pd.DataFrame:
        """単一クエリを実行

        Args:
            db_id: データベースID
            query: SQLクエリ
            params: クエリパラメータ

        Returns:
            pd.DataFrame: クエリ結果

        Raises:
            KeyError: 指定されたデータベースIDが存在しない場合
        """
        if db_id not in self.adapters:
            raise KeyError(f"データベースID '{db_id}' が見つかりません")

        adapter = self.adapters[db_id]
        logger.info(f"クエリ実行: {db_id}")
        logger.debug(f"  SQL: {query[:100]}...")

        return adapter.execute_query(query, params)

    def execute_parallel_queries(
        self,
        query_configs: List[Dict[str, Any]],
        max_workers: int = 5
    ) -> Dict[str, pd.DataFrame]:
        """複数クエリを並列実行

        Args:
            query_configs: クエリ設定リスト
                例: [
                    {
                        'name': 'daily_metrics',
                        'database_id': 'postgres1',
                        'query': 'SELECT ...',
                        'params': {...}
                    }
                ]
            max_workers: 最大並列ワーカー数

        Returns:
            Dict[str, pd.DataFrame]: クエリ名をキー、DataFrameを値とする辞書
        """
        logger.info(
            f"並列クエリ実行開始: {len(query_configs)} クエリ, "
            f"{max_workers} ワーカー"
        )

        results: Dict[str, pd.DataFrame] = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 全クエリを並列実行
            futures = {}

            for query_config in query_configs:
                name = query_config['name']
                db_id = query_config['database_id']
                query = query_config['query']
                params = query_config.get('params', {})

                # クエリをスレッドプールにサブミット
                future = executor.submit(
                    self._execute_query_safe,
                    db_id,
                    query,
                    params
                )
                futures[future] = name

            # 結果を収集
            for future in as_completed(futures):
                query_name = futures[future]

                try:
                    df = future.result()
                    results[query_name] = df
                    logger.info(f"✓ クエリ完了: {query_name} ({len(df)} 行)")

                except Exception as e:
                    logger.error(f"✗ クエリ失敗: {query_name} - {e}")
                    # 空のDataFrameを返す（後続処理を継続）
                    results[query_name] = pd.DataFrame()

        logger.info(f"✓ 並列クエリ実行完了: {len(results)} 件")
        return results

    def _execute_query_safe(
        self,
        db_id: str,
        query: str,
        params: Dict[str, Any]
    ) -> pd.DataFrame:
        """クエリを安全に実行（エラーハンドリング付き）

        Args:
            db_id: データベースID
            query: SQLクエリ
            params: クエリパラメータ

        Returns:
            pd.DataFrame: クエリ結果
        """
        try:
            return self.execute_query(db_id, query, params)
        except Exception as e:
            logger.error(f"クエリ実行エラー ({db_id}): {e}")
            raise

    def execute_chunked_query(
        self,
        db_id: str,
        query: str,
        chunk_size: int = 10000,
        params: Dict[str, Any] = None
    ) -> Generator[pd.DataFrame, None, None]:
        """大量データをチャンク処理で取得

        メモリ効率的に大量データを処理するため、指定サイズずつ取得します。

        Args:
            db_id: データベースID
            query: SQLクエリ（LIMIT/OFFSETを含まない）
            chunk_size: チャンクサイズ（行数）
            params: クエリパラメータ

        Yields:
            pd.DataFrame: チャンクDataFrame

        Example:
            >>> for chunk_df in service.execute_chunked_query('postgres1', 'SELECT * FROM large_table'):
            ...     process_chunk(chunk_df)
        """
        if db_id not in self.adapters:
            raise KeyError(f"データベースID '{db_id}' が見つかりません")

        adapter = self.adapters[db_id]
        offset = 0
        chunk_index = 0

        logger.info(f"チャンク処理開始: {db_id}, chunk_size={chunk_size}")

        while True:
            # LIMIT/OFFSET を追加
            chunk_query = f"{query} LIMIT {chunk_size} OFFSET {offset}"

            try:
                chunk_df = adapter.execute_query(chunk_query, params)

                if chunk_df.empty:
                    logger.info(f"✓ チャンク処理完了: {chunk_index} チャンク取得")
                    break

                chunk_index += 1
                logger.debug(
                    f"  チャンク {chunk_index}: {len(chunk_df)} 行 "
                    f"(offset={offset})"
                )

                yield chunk_df

                offset += chunk_size

            except Exception as e:
                logger.error(f"✗ チャンク処理エラー (offset={offset}): {e}")
                raise

    def get_database_info(self, db_id: str) -> Dict[str, Any]:
        """データベース接続情報を取得

        Args:
            db_id: データベースID

        Returns:
            Dict[str, Any]: 接続情報（パスワード除外）
        """
        if db_id not in self.adapters:
            raise KeyError(f"データベースID '{db_id}' が見つかりません")

        return self.adapters[db_id].get_connection_info()

    def health_check_all(self) -> Dict[str, bool]:
        """全データベースのヘルスチェック

        Returns:
            Dict[str, bool]: データベースID: ヘルスチェック結果
        """
        logger.info("全データベースのヘルスチェック実行中...")

        results = {}
        for db_id, adapter in self.adapters.items():
            is_healthy = adapter.health_check()
            results[db_id] = is_healthy

            status = "✓ 正常" if is_healthy else "✗ 異常"
            logger.info(f"  {db_id}: {status}")

        return results

    def close_all(self) -> None:
        """全データベース接続をクローズ"""
        logger.info("全データベース接続をクローズ中...")

        for db_id, adapter in self.adapters.items():
            try:
                adapter.close()
                logger.debug(f"  ✓ {db_id} クローズ")
            except Exception as e:
                logger.error(f"  ✗ {db_id} クローズエラー: {e}")

        self.adapters.clear()
        logger.info("✓ 全データベース接続をクローズしました")

    def __enter__(self):
        """コンテキストマネージャー: with文サポート"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """コンテキストマネージャー: 自動クローズ"""
        self.close_all()

    def __del__(self):
        """デストラクタ: 確実にクローズ"""
        if self.adapters:
            self.close_all()
