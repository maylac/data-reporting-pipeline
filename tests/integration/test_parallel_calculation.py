"""
並列計算統合テスト

複数のDataFrameに対して並列統計計算を実行するテストです。
"""

import pytest
import pandas as pd
import numpy as np

from src.services.calculation_service import CalculationService


@pytest.fixture
def sample_dataframes():
    """テスト用DataFrame"""
    # DataFrame 1: センサーデータ
    df1 = pd.DataFrame({
        'temperature': [23.5, 24.1, 24.8, 25.2, 25.9, 22.8, 23.2, 23.7, 24.0, 24.5],
        'humidity': [65.0, 63.5, 62.0, 60.5, 59.0, 68.0, 67.0, 66.0, 65.0, 64.0],
        'pressure': [1013.25, 1013.50, 1013.75, 1014.00, 1014.25, 1012.50, 1012.75, 1013.00, 1013.25, 1013.50]
    })

    # DataFrame 2: メトリクスデータ
    df2 = pd.DataFrame({
        'cpu_usage': [45.2, 52.8, 38.5, 61.3, 55.7],
        'memory_usage': [72.1, 75.8, 68.9, 81.2, 78.5]
    })

    return {
        'sensor_data': df1,
        'metrics_data': df2
    }


@pytest.fixture
def calculator_configs():
    """計算エンジン設定"""
    return {
        'pandas_calc': {'type': 'pandas'},
        'numpy_calc': {'type': 'numpy'}
    }


@pytest.fixture
def calculation_service(calculator_configs):
    """CalculationServiceインスタンス"""
    return CalculationService(calculator_configs)


class TestParallelCalculation:
    """並列計算テスト"""

    def test_initialize_calculators(self, calculation_service):
        """計算エンジンが初期化される"""
        assert 'pandas_calc' in calculation_service.calculators
        assert 'numpy_calc' in calculation_service.calculators

    def test_single_calculation(self, calculation_service, sample_dataframes):
        """単一計算実行"""
        df = sample_dataframes['sensor_data']

        config = {
            'columns': ['temperature', 'humidity']
        }

        result = calculation_service.calculate('pandas_calc', df, config)

        # 結果が返される
        assert 'temperature' in result
        assert 'humidity' in result

        # 統計値が含まれる
        assert 'avg' in result['temperature']
        assert 'max' in result['temperature']
        assert 'min' in result['temperature']
        assert 'std' in result['temperature']

    def test_parallel_calculation(self, calculation_service, sample_dataframes):
        """複数計算を並列実行"""
        calc_configs = [
            {
                'name': 'sensor_statistics',
                'dataframe': 'sensor_data',
                'calculator': 'pandas_calc',
                'columns': ['temperature', 'humidity', 'pressure'],
                'time_series_analysis': False
            },
            {
                'name': 'metrics_statistics',
                'dataframe': 'metrics_data',
                'calculator': 'numpy_calc',
                'columns': ['cpu_usage', 'memory_usage']
            }
        ]

        results = calculation_service.calculate_parallel(
            sample_dataframes,
            calc_configs,
            max_workers=2
        )

        # 両方の計算結果が返される
        assert 'sensor_statistics' in results
        assert 'metrics_statistics' in results

        # センサー統計
        sensor_stats = results['sensor_statistics']
        assert 'temperature' in sensor_stats
        assert 'humidity' in sensor_stats
        assert 'pressure' in sensor_stats

        # メトリクス統計
        metrics_stats = results['metrics_statistics']
        assert 'cpu_usage' in metrics_stats
        assert 'memory_usage' in metrics_stats

    def test_pandas_calculator_statistics(self, calculation_service, sample_dataframes):
        """pandas計算エンジンの統計計算"""
        df = sample_dataframes['sensor_data']

        config = {
            'columns': ['temperature'],
            'calculate_percentiles': True
        }

        result = calculation_service.calculate('pandas_calc', df, config)

        # 基本統計量
        assert 'avg' in result['temperature']
        assert 'max' in result['temperature']
        assert 'min' in result['temperature']
        assert 'std' in result['temperature']
        assert 'median' in result['temperature']

        # パーセンタイル
        assert 'percentile_25' in result['temperature']
        assert 'percentile_50' in result['temperature']
        assert 'percentile_75' in result['temperature']

        # 値の妥当性確認
        temp_data = df['temperature']
        assert result['temperature']['avg'] == pytest.approx(temp_data.mean())
        assert result['temperature']['max'] == pytest.approx(temp_data.max())
        assert result['temperature']['min'] == pytest.approx(temp_data.min())

    def test_numpy_calculator_statistics(self, calculation_service, sample_dataframes):
        """numpy計算エンジンの統計計算"""
        df = sample_dataframes['metrics_data']

        config = {
            'columns': ['cpu_usage'],
            'calculate_percentiles': True
        }

        result = calculation_service.calculate('numpy_calc', df, config)

        # 基本統計量
        assert 'avg' in result['cpu_usage']
        assert 'max' in result['cpu_usage']
        assert 'min' in result['cpu_usage']
        assert 'std' in result['cpu_usage']

        # パーセンタイル（オプション指定時）
        assert 'percentile_50' in result['cpu_usage']

        # 値の妥当性確認
        cpu_data = df['cpu_usage'].values
        assert result['cpu_usage']['avg'] == pytest.approx(np.mean(cpu_data))
        assert result['cpu_usage']['max'] == pytest.approx(np.max(cpu_data))
        assert result['cpu_usage']['min'] == pytest.approx(np.min(cpu_data))

    def test_time_series_analysis(self, calculation_service, sample_dataframes):
        """時系列分析"""
        df = sample_dataframes['sensor_data']

        config = {
            'columns': ['temperature'],
            'time_series_analysis': True,
            'rolling_window_days': 3
        }

        result = calculation_service.calculate('pandas_calc', df, config)

        # 移動平均が含まれる
        assert 'rolling_avg_3d' in result['temperature']

    def test_batch_calculation(self, calculation_service, sample_dataframes):
        """バッチ計算（順次実行）"""
        calc_configs = [
            {
                'name': 'calc1',
                'dataframe': 'sensor_data',
                'calculator': 'pandas_calc',
                'columns': ['temperature']
            },
            {
                'name': 'calc2',
                'dataframe': 'metrics_data',
                'calculator': 'numpy_calc',
                'columns': ['cpu_usage']
            }
        ]

        results = calculation_service.calculate_batch(
            sample_dataframes,
            calc_configs
        )

        # 両方の結果が返される
        assert 'calc1' in results
        assert 'calc2' in results

    def test_calculation_with_missing_dataframe(self, calculation_service, sample_dataframes):
        """存在しないDataFrameへの計算"""
        calc_configs = [
            {
                'name': 'invalid_calc',
                'dataframe': 'nonexistent_df',
                'calculator': 'pandas_calc',
                'columns': ['col1']
            }
        ]

        results = calculation_service.calculate_parallel(
            sample_dataframes,
            calc_configs
        )

        # エラー情報が返される
        assert 'invalid_calc' in results
        assert 'error' in results['invalid_calc']

    def test_get_calculator_info(self, calculation_service):
        """計算エンジン情報取得"""
        pandas_info = calculation_service.get_calculator_info('pandas_calc')
        numpy_info = calculation_service.get_calculator_info('numpy_calc')

        # エンジン情報が含まれる
        assert pandas_info['name'] == 'pandas'
        assert 'version' in pandas_info

        assert numpy_info['name'] == 'numpy'
        assert 'version' in numpy_info

    def test_list_calculators(self, calculation_service):
        """計算エンジン一覧取得"""
        calculators = calculation_service.list_calculators()

        assert 'pandas_calc' in calculators
        assert 'numpy_calc' in calculators
