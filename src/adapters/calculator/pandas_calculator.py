"""
Pandas計算エンジンアダプター

pandasを使用した統計計算実装。
時系列分析、移動平均、パーセンタイルなど豊富な機能を提供します。
"""

import logging
from typing import Dict, Any
import pandas as pd
import numpy as np

from .base import CalculatorAdapter, CalculationError

logger = logging.getLogger(__name__)


class PandasCalculator(CalculatorAdapter):
    """Pandas計算エンジン実装

    pandasの豊富な統計機能を活用した計算エンジン。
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

        logger.info(f"統計計算開始: {len(columns)} カラム, {len(df)} 行")

        results = {}

        for column in columns:
            if column not in df.columns:
                logger.warning(f"カラム '{column}' がDataFrameに存在しません")
                continue

            try:
                col_results = self._calculate_column_statistics(
                    df[column],
                    config
                )
                results[column] = col_results
                logger.debug(f"  ✓ {column}: {col_results}")

            except Exception as e:
                logger.error(f"  ✗ {column} の計算エラー: {e}")
                results[column] = {'error': str(e)}

        logger.info(f"✓ 統計計算完了: {len(results)} カラム")
        return results

    def _calculate_column_statistics(
        self,
        series: pd.Series,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """単一カラムの統計計算

        Args:
            series: 計算対象のSeries
            config: 計算設定

        Returns:
            Dict[str, Any]: カラムの統計情報
        """
        stats = {}

        # 基本統計量
        stats['count'] = int(series.count())
        stats['avg'] = float(series.mean())
        stats['max'] = float(series.max())
        stats['min'] = float(series.min())
        stats['std'] = float(series.std())
        stats['median'] = float(series.median())

        # NULL値情報
        stats['null_count'] = int(series.isna().sum())
        stats['null_percentage'] = float(series.isna().mean() * 100)

        # パーセンタイル
        if config.get('calculate_percentiles', False):
            stats['percentile_25'] = float(series.quantile(0.25))
            stats['percentile_50'] = float(series.quantile(0.50))  # median
            stats['percentile_75'] = float(series.quantile(0.75))
            stats['percentile_90'] = float(series.quantile(0.90))
            stats['percentile_95'] = float(series.quantile(0.95))
            stats['percentile_99'] = float(series.quantile(0.99))

        # 時系列分析
        if config.get('time_series_analysis', False):
            rolling_window = config.get('rolling_window_days', 7)

            # 移動平均
            rolling_avg = series.rolling(window=rolling_window).mean()
            stats[f'rolling_avg_{rolling_window}d'] = float(rolling_avg.iloc[-1]) if not rolling_avg.empty else None

            # 移動標準偏差
            rolling_std = series.rolling(window=rolling_window).std()
            stats[f'rolling_std_{rolling_window}d'] = float(rolling_std.iloc[-1]) if not rolling_std.empty else None

        # 異常値検出（オプション）
        if config.get('detect_anomalies', False):
            threshold = config.get('anomaly_threshold', 3.0)
            mean = series.mean()
            std = series.std()

            # 3σ法
            upper_bound = mean + (threshold * std)
            lower_bound = mean - (threshold * std)

            anomalies = series[(series > upper_bound) | (series < lower_bound)]
            stats['anomaly_count'] = len(anomalies)
            stats['anomaly_percentage'] = float(len(anomalies) / len(series) * 100)

        return stats

    def supports_parallel(self) -> bool:
        """並列計算をサポートするか

        Pandasは基本的に単一スレッドで動作しますが、
        複数カラムの計算は外部で並列化可能です。

        Returns:
            bool: False（内部では並列化しない）
        """
        return False

    def get_engine_info(self) -> Dict[str, Any]:
        """計算エンジン情報を取得

        Returns:
            Dict[str, Any]: エンジン情報
        """
        return {
            'name': 'pandas',
            'version': pd.__version__,
            'description': 'Pandas統計計算エンジン',
            'features': [
                'basic_statistics',
                'percentiles',
                'time_series_analysis',
                'rolling_averages',
                'anomaly_detection'
            ]
        }
