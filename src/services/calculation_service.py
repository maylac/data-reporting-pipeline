"""
計算サービスモジュール

複数のDataFrameに対する並列統計計算を提供します。
"""

import logging
from typing import Dict, List, Any
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd

from src.adapters.calculator.factory import CalculatorFactory
from src.adapters.calculator.base import CalculatorAdapter

logger = logging.getLogger(__name__)


class CalculationService:
    """計算サービス

    複数のDataFrameに対して並列に統計計算を実行します。
    """

    def __init__(self, calculator_configs: Dict[str, Dict[str, Any]]):
        """
        Args:
            calculator_configs: 計算エンジン設定
                例: {
                    'pandas_calc': {'type': 'pandas'},
                    'numpy_calc': {'type': 'numpy'}
                }
        """
        self.calculators: Dict[str, CalculatorAdapter] = {}
        self._initialize_calculators(calculator_configs)

    def _initialize_calculators(
        self,
        calculator_configs: Dict[str, Dict[str, Any]]
    ) -> None:
        """計算エンジンを初期化

        Args:
            calculator_configs: 計算エンジン設定
        """
        logger.info(f"計算エンジン初期化中: {len(calculator_configs)} 個")

        for name, config in calculator_configs.items():
            calc_type = config['type']

            try:
                # ファクトリで計算エンジン生成
                calculator = CalculatorFactory.create(calc_type)
                self.calculators[name] = calculator

                engine_info = calculator.get_engine_info()
                logger.info(
                    f"✓ 計算エンジン初期化: {name} "
                    f"({engine_info['name']} v{engine_info['version']})"
                )

            except Exception as e:
                logger.error(f"✗ 計算エンジン初期化失敗: {name} ({calc_type}) - {e}")
                raise

        logger.info(f"✓ {len(self.calculators)} 個の計算エンジンを初期化しました")

    def calculate(
        self,
        calculator_name: str,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """単一計算を実行

        Args:
            calculator_name: 計算エンジン名
            df: 計算対象のDataFrame
            config: 計算設定

        Returns:
            Dict[str, Any]: 計算結果

        Raises:
            KeyError: 指定された計算エンジンが存在しない場合
        """
        if calculator_name not in self.calculators:
            raise KeyError(f"計算エンジン '{calculator_name}' が見つかりません")

        calculator = self.calculators[calculator_name]
        logger.info(f"計算実行: {calculator_name}")

        return calculator.calculate_statistics(df, config)

    def calculate_parallel(
        self,
        dataframes: Dict[str, pd.DataFrame],
        calc_configs: List[Dict[str, Any]],
        max_workers: int = 3
    ) -> Dict[str, Dict[str, Any]]:
        """複数の計算を並列実行

        Args:
            dataframes: DataFrame辞書（名前: DataFrame）
            calc_configs: 計算設定リスト
                例: [
                    {
                        'name': 'db1_statistics',
                        'dataframe': 'db1_daily_metrics',
                        'calculator': 'pandas_calc',
                        'columns': ['temperature', 'humidity'],
                        'time_series_analysis': True
                    }
                ]
            max_workers: 最大並列ワーカー数

        Returns:
            Dict[str, Dict[str, Any]]: 計算結果辞書
                キー: 計算名、値: 計算結果
        """
        logger.info(
            f"並列計算実行開始: {len(calc_configs)} 計算, "
            f"{max_workers} ワーカー"
        )

        results: Dict[str, Dict[str, Any]] = {}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # 全計算を並列実行
            futures = {}

            for calc_config in calc_configs:
                name = calc_config['name']
                df_name = calc_config['dataframe']
                calculator_name = calc_config['calculator']

                # DataFrameの存在確認
                if df_name not in dataframes:
                    logger.error(
                        f"✗ DataFrame '{df_name}' が見つかりません (計算: {name})"
                    )
                    results[name] = {'error': f'DataFrame not found: {df_name}'}
                    continue

                df = dataframes[df_name]

                # 計算をスレッドプールにサブミット
                future = executor.submit(
                    self._calculate_safe,
                    calculator_name,
                    df,
                    calc_config
                )
                futures[future] = name

            # 結果を収集
            for future in as_completed(futures):
                calc_name = futures[future]

                try:
                    result = future.result()
                    results[calc_name] = result
                    logger.info(f"✓ 計算完了: {calc_name}")

                except Exception as e:
                    logger.error(f"✗ 計算失敗: {calc_name} - {e}")
                    results[calc_name] = {'error': str(e)}

        logger.info(f"✓ 並列計算実行完了: {len(results)} 件")
        return results

    def _calculate_safe(
        self,
        calculator_name: str,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """計算を安全に実行（エラーハンドリング付き）

        Args:
            calculator_name: 計算エンジン名
            df: DataFrame
            config: 計算設定

        Returns:
            Dict[str, Any]: 計算結果
        """
        try:
            return self.calculate(calculator_name, df, config)
        except Exception as e:
            logger.error(f"計算エラー ({calculator_name}): {e}")
            raise

    def calculate_batch(
        self,
        dataframes: Dict[str, pd.DataFrame],
        calc_configs: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """バッチ計算（順次実行）

        並列化せず順次実行します。デバッグ時やリソース制約がある場合に使用。

        Args:
            dataframes: DataFrame辞書
            calc_configs: 計算設定リスト

        Returns:
            Dict[str, Dict[str, Any]]: 計算結果辞書
        """
        logger.info(f"バッチ計算実行開始: {len(calc_configs)} 計算")

        results: Dict[str, Dict[str, Any]] = {}

        for calc_config in calc_configs:
            name = calc_config['name']
            df_name = calc_config['dataframe']
            calculator_name = calc_config['calculator']

            # DataFrameの存在確認
            if df_name not in dataframes:
                logger.error(
                    f"✗ DataFrame '{df_name}' が見つかりません (計算: {name})"
                )
                results[name] = {'error': f'DataFrame not found: {df_name}'}
                continue

            df = dataframes[df_name]

            try:
                result = self.calculate(calculator_name, df, calc_config)
                results[name] = result
                logger.info(f"✓ 計算完了: {name}")

            except Exception as e:
                logger.error(f"✗ 計算失敗: {name} - {e}")
                results[name] = {'error': str(e)}

        logger.info(f"✓ バッチ計算完了: {len(results)} 件")
        return results

    def get_calculator_info(self, calculator_name: str) -> Dict[str, Any]:
        """計算エンジン情報を取得

        Args:
            calculator_name: 計算エンジン名

        Returns:
            Dict[str, Any]: エンジン情報
        """
        if calculator_name not in self.calculators:
            raise KeyError(f"計算エンジン '{calculator_name}' が見つかりません")

        return self.calculators[calculator_name].get_engine_info()

    def list_calculators(self) -> List[str]:
        """利用可能な計算エンジン一覧を取得

        Returns:
            List[str]: 計算エンジン名のリスト
        """
        return list(self.calculators.keys())
