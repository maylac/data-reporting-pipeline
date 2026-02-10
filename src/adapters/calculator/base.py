"""
計算エンジンアダプター抽象基底クラス

全ての計算エンジン実装の共通インターフェースを定義します。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
import pandas as pd


class CalculatorAdapter(ABC):
    """計算エンジンアダプター抽象基底クラス

    新しい計算エンジン（カスタム計算ロジック等）を追加する場合は、
    このクラスを継承して実装します。
    """

    @abstractmethod
    def calculate_statistics(
        self,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """統計計算を実行

        Args:
            df: 計算対象のDataFrame
            config: 計算設定
                例: {
                    'columns': ['temperature', 'humidity'],
                    'time_series_analysis': True,
                    'rolling_window_days': 7
                }

        Returns:
            Dict[str, Any]: 計算結果
                例: {
                    'temperature': {
                        'avg': 23.5,
                        'max': 35.2,
                        'min': 10.1,
                        'std': 5.3,
                        'rolling_avg_7d': 24.1
                    }
                }
        """
        pass

    @abstractmethod
    def supports_parallel(self) -> bool:
        """並列計算をサポートするか

        Returns:
            bool: 並列計算対応の場合True
        """
        pass

    @abstractmethod
    def get_engine_info(self) -> Dict[str, Any]:
        """計算エンジン情報を取得

        Returns:
            Dict[str, Any]: エンジン情報（名前、バージョン等）
        """
        pass


class CalculationError(Exception):
    """計算エラー"""
    pass
