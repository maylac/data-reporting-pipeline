"""
計算エンジンアダプターファクトリ

設定に基づいて適切な計算エンジンアダプターインスタンスを生成します。
"""

import logging
from typing import Dict, Type

from .base import CalculatorAdapter
from .pandas_calculator import PandasCalculator
from .numpy_calculator import NumpyCalculator

logger = logging.getLogger(__name__)


class CalculatorFactory:
    """計算エンジンアダプターファクトリ

    ファクトリパターンを使用して、計算エンジン種別に応じた
    アダプターを生成します。
    """

    # 登録されている計算エンジン
    _calculators: Dict[str, Type[CalculatorAdapter]] = {
        'pandas': PandasCalculator,
        'numpy': NumpyCalculator,
        # 将来の拡張:
        # 'dask': DaskCalculator,        # 分散計算
        # 'polars': PolarsCalculator,    # 高速DataFrame
        # 'custom': CustomCalculator,    # カスタム計算ロジック
    }

    @classmethod
    def create(cls, calculator_type: str) -> CalculatorAdapter:
        """計算エンジンアダプターを生成

        Args:
            calculator_type: 計算エンジン種別 ('pandas', 'numpy', 等)

        Returns:
            CalculatorAdapter: 計算エンジンアダプター

        Raises:
            ValueError: サポートされていない計算エンジン種別の場合

        Example:
            >>> factory = CalculatorFactory()
            >>> calculator = factory.create('pandas')
            >>> result = calculator.calculate_statistics(df, config)
        """
        # 小文字に正規化
        calculator_type_normalized = calculator_type.lower().strip()

        # アダプタークラスを取得
        calculator_class = cls._calculators.get(calculator_type_normalized)

        if not calculator_class:
            supported_types = ', '.join(cls._calculators.keys())
            raise ValueError(
                f"サポートされていない計算エンジン種別です: {calculator_type}\n"
                f"サポート種別: {supported_types}"
            )

        # インスタンス生成
        logger.debug(
            f"計算エンジンアダプター生成: {calculator_type} -> "
            f"{calculator_class.__name__}"
        )
        return calculator_class()

    @classmethod
    def register_calculator(
        cls,
        calculator_type: str,
        calculator_class: Type[CalculatorAdapter]
    ) -> None:
        """新しい計算エンジンを登録

        カスタム計算エンジンを追加する場合に使用します。

        Args:
            calculator_type: 計算エンジン種別名
            calculator_class: CalculatorAdapterを継承したクラス

        Example:
            >>> class MyCustomCalculator(CalculatorAdapter):
            ...     pass
            >>> CalculatorFactory.register_calculator('custom', MyCustomCalculator)
        """
        if not issubclass(calculator_class, CalculatorAdapter):
            raise TypeError(
                f"calculator_classはCalculatorAdapterを継承している必要があります: "
                f"{calculator_class}"
            )

        calculator_type_normalized = calculator_type.lower().strip()
        cls._calculators[calculator_type_normalized] = calculator_class
        logger.info(
            f"✓ 計算エンジン登録: {calculator_type} -> {calculator_class.__name__}"
        )

    @classmethod
    def list_supported_types(cls) -> list[str]:
        """サポートされている計算エンジン種別一覧を取得

        Returns:
            list[str]: サポートされている計算エンジン種別のリスト
        """
        return sorted(cls._calculators.keys())

    @classmethod
    def get_engine_info(cls, calculator_type: str) -> Dict[str, any]:
        """計算エンジンの情報を取得

        Args:
            calculator_type: 計算エンジン種別

        Returns:
            Dict[str, any]: エンジン情報
        """
        calculator = cls.create(calculator_type)
        return calculator.get_engine_info()
