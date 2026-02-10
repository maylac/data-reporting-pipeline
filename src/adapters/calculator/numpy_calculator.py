"""
NumPy計算エンジンアダプター

NumPyを使用した軽量・高速な統計計算実装。
大量データ処理に最適化されています。
"""

import logging
from typing import Dict, Any
import pandas as pd
import numpy as np

from .base import CalculatorAdapter, CalculationError

logger = logging.getLogger(__name__)


class NumpyCalculator(CalculatorAdapter):
    """NumPy計算エンジン実装

    軽量で高速な計算が必要な場合に使用します。
    pandasよりも機能は少ないですが、大規模データに対応できます。
    """

    def calculate_statistics(
        self,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """統計計算を実行

        Args:
            df: 計算対象のDataFrame
            config: 計算設定

        Returns:
            Dict[str, Any]: 計算結果
        """
        if df.empty:
            logger.warning("空のDataFrameが渡されました")
            return {}

        columns = config.get('columns', [])
        if not columns:
            logger.warning("計算対象カラムが指定されていません")
            return {}

        logger.info(f"NumPy統計計算開始: {len(columns)} カラム, {len(df)} 行")

        results = {}

        for column in columns:
            if column not in df.columns:
                logger.warning(f"カラム '{column}' がDataFrameに存在しません")
                continue

            try:
                # NumPy配列に変換
                data = df[column].values

                col_results = self._calculate_column_statistics_numpy(
                    data,
                    config
                )
                results[column] = col_results
                logger.debug(f"  ✓ {column}: 計算完了")

            except Exception as e:
                logger.error(f"  ✗ {column} の計算エラー: {e}")
                results[column] = {'error': str(e)}

        logger.info(f"✓ NumPy統計計算完了: {len(results)} カラム")
        return results

    def _calculate_column_statistics_numpy(
        self,
        data: np.ndarray,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """NumPyを使用した統計計算

        Args:
            data: NumPy配列
            config: 計算設定

        Returns:
            Dict[str, Any]: 統計情報
        """
        # NaN除去（オプション）
        if config.get('ignore_nan', True):
            clean_data = data[~np.isnan(data)]
        else:
            clean_data = data

        if len(clean_data) == 0:
            logger.warning("有効なデータがありません（全てNaN）")
            return {
                'count': 0,
                'avg': None,
                'max': None,
                'min': None,
                'std': None
            }

        stats = {}

        # 基本統計量（NumPy高速計算）
        stats['count'] = int(len(clean_data))
        stats['avg'] = float(np.mean(clean_data))
        stats['max'] = float(np.max(clean_data))
        stats['min'] = float(np.min(clean_data))
        stats['std'] = float(np.std(clean_data))

        # NULL値情報
        stats['null_count'] = int(np.isnan(data).sum())
        stats['null_percentage'] = float(np.isnan(data).mean() * 100)

        # パーセンタイル（オプション）
        if config.get('calculate_percentiles', False):
            stats['percentile_25'] = float(np.percentile(clean_data, 25))
            stats['percentile_50'] = float(np.percentile(clean_data, 50))
            stats['percentile_75'] = float(np.percentile(clean_data, 75))
            stats['percentile_90'] = float(np.percentile(clean_data, 90))
            stats['percentile_95'] = float(np.percentile(clean_data, 95))
            stats['percentile_99'] = float(np.percentile(clean_data, 99))

        return stats

    def supports_parallel(self) -> bool:
        """並列計算をサポートするか

        NumPyは内部でBLASライブラリを使用し、
        自動的に並列化される場合があります。

        Returns:
            bool: True（条件付き並列対応）
        """
        return True

    def get_engine_info(self) -> Dict[str, Any]:
        """計算エンジン情報を取得

        Returns:
            Dict[str, Any]: エンジン情報
        """
        return {
            'name': 'numpy',
            'version': np.__version__,
            'description': 'NumPy軽量高速計算エンジン',
            'features': [
                'basic_statistics',
                'percentiles',
                'high_performance',
                'large_data_support'
            ],
            'use_cases': [
                '大規模データ（100万行以上）',
                '高速処理が必要な場合',
                'メモリ効率重視'
            ]
        }
