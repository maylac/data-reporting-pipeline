# カスタム計算ロジックを追加する方法

このガイドでは、新しい計算ロジック（統計処理、異常値検出等）を追加する手順を説明します。

## 既存の計算エンジン

- **pandas_calculator**: 時系列分析、パーセンタイル、移動平均対応
- **numpy_calculator**: 軽量高速な基本統計量計算

## 追加が必要なケース

- 独自のビジネスロジック（KPI計算等）
- 機械学習モデルの統合（異常検出、予測等）
- 特殊な統計処理（季節性分解、相関分析等）

## 追加手順

### ステップ1: 計算アダプター作成

**src/adapters/calculator/anomaly_detector.py**:

```python
"""異常値検出計算アダプター"""

from typing import Dict, Any
import pandas as pd
import numpy as np
import logging

from src.adapters.calculator.base import CalculatorAdapter

logger = logging.getLogger(__name__)


class AnomalyDetectorCalculator(CalculatorAdapter):
    """
    異常値検出計算エンジン
    
    IQR法とZ-score法で異常値を検出
    """

    def calculate_statistics(
        self,
        df: pd.DataFrame,
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        統計計算実行
        
        Args:
            df: 入力DataFrame
            config: 計算設定
                - columns: 対象カラムリスト
                - method: 'iqr' or 'zscore'
                - threshold: しきい値（IQR倍率 or Z-score値）
        
        Returns:
            計算結果辞書
        """
        columns = config.get('columns', [])
        method = config.get('method', 'iqr')
        threshold = config.get('threshold', 1.5)
        
        results = {}
        
        for column in columns:
            if column not in df.columns:
                logger.warning(f"Column not found: {column}")
                continue
            
            series = df[column].dropna()
            
            if len(series) == 0:
                logger.warning(f"No data for column: {column}")
                continue
            
            # 異常値検出
            if method == 'iqr':
                outliers = self._detect_outliers_iqr(series, threshold)
            elif method == 'zscore':
                outliers = self._detect_outliers_zscore(series, threshold)
            else:
                logger.error(f"Unknown method: {method}")
                continue
            
            # 結果作成
            results[column] = {
                'total_count': len(series),
                'outlier_count': len(outliers),
                'outlier_percentage': len(outliers) / len(series) * 100,
                'outlier_values': outliers.tolist()[:10],  # 最大10個
                'avg': float(series.mean()),
                'std': float(series.std()),
                'min': float(series.min()),
                'max': float(series.max()),
            }
            
            logger.info(
                f"Anomaly detection for {column}: "
                f"{len(outliers)}/{len(series)} outliers "
                f"({results[column]['outlier_percentage']:.2f}%)"
            )
        
        return results

    def _detect_outliers_iqr(
        self,
        series: pd.Series,
        threshold: float = 1.5
    ) -> pd.Series:
        """IQR法で異常値検出"""
        Q1 = series.quantile(0.25)
        Q3 = series.quantile(0.75)
        IQR = Q3 - Q1
        
        lower_bound = Q1 - threshold * IQR
        upper_bound = Q3 + threshold * IQR
        
        outliers = series[(series < lower_bound) | (series > upper_bound)]
        return outliers

    def _detect_outliers_zscore(
        self,
        series: pd.Series,
        threshold: float = 3.0
    ) -> pd.Series:
        """Z-score法で異常値検出"""
        mean = series.mean()
        std = series.std()
        
        if std == 0:
            return pd.Series(dtype=float)
        
        z_scores = np.abs((series - mean) / std)
        outliers = series[z_scores > threshold]
        return outliers

    def supports_parallel(self) -> bool:
        """並列計算対応"""
        return True
```

### ステップ2: ファクトリに登録

**src/adapters/calculator/factory.py** を編集:

```python
from src.adapters.calculator.anomaly_detector import AnomalyDetectorCalculator

class CalculatorFactory:
    _calculators = {
        'pandas': PandasCalculator,
        'numpy': NumpyCalculator,
        'anomaly_detector': AnomalyDetectorCalculator,  # ← 追加
    }
```

### ステップ3: パイプライン設定に追加

**config/pipeline.yml** を編集:

```yaml
calculators:
  pandas_calc:
    type: pandas

  anomaly_calc:      # ← 追加
    type: anomaly_detector

calculations:
  # 既存の統計計算
  - name: sensor_statistics
    dataframe: db1_daily_metrics
    calculator: pandas_calc
    columns: [temperature, humidity]

  # 異常値検出（追加）
  - name: sensor_anomalies
    dataframe: db1_daily_metrics
    calculator: anomaly_calc
    columns: [temperature, humidity]
    method: iqr        # 'iqr' or 'zscore'
    threshold: 1.5     # IQR倍率
```

### ステップ4: ユニットテスト作成

**tests/unit/adapters/test_anomaly_detector.py**:

```python
import pytest
import pandas as pd
import numpy as np

from src.adapters.calculator.anomaly_detector import AnomalyDetectorCalculator


class TestAnomalyDetectorCalculator:
    def test_iqr_anomaly_detection(self):
        """IQR法の異常値検出"""
        calculator = AnomalyDetectorCalculator()
        
        # テストデータ（異常値を含む）
        data = [10, 12, 11, 13, 12, 100, 11, 10, 12, 13]  # 100が異常値
        df = pd.DataFrame({'value': data})
        
        config = {
            'columns': ['value'],
            'method': 'iqr',
            'threshold': 1.5
        }
        
        result = calculator.calculate_statistics(df, config)
        
        # 異常値が検出されている
        assert result['value']['outlier_count'] > 0
        assert 100 in result['value']['outlier_values']

    def test_zscore_anomaly_detection(self):
        """Z-score法の異常値検出"""
        calculator = AnomalyDetectorCalculator()
        
        # 正規分布に近いデータ + 異常値
        np.random.seed(42)
        normal_data = np.random.normal(50, 10, 100)
        outliers = [150, 160]  # 明らかな異常値
        data = np.concatenate([normal_data, outliers])
        
        df = pd.DataFrame({'value': data})
        
        config = {
            'columns': ['value'],
            'method': 'zscore',
            'threshold': 3.0
        }
        
        result = calculator.calculate_statistics(df, config)
        
        # 異常値が検出されている
        assert result['value']['outlier_count'] >= 2
        assert result['value']['outlier_percentage'] > 0

    def test_supports_parallel(self):
        """並列計算対応確認"""
        calculator = AnomalyDetectorCalculator()
        assert calculator.supports_parallel() is True
```

### ステップ5: 統合テスト

**tests/integration/test_custom_calculator.py**:

```python
import pytest
import pandas as pd

from src.services.calculation_service import CalculationService


@pytest.fixture
def calculation_service():
    """CalculationServiceインスタンス"""
    calculator_configs = {
        'anomaly_calc': {'type': 'anomaly_detector'}
    }
    return CalculationService(calculator_configs)


def test_anomaly_detection_integration(calculation_service):
    """異常値検出の統合テスト"""
    # テストデータ
    df = pd.DataFrame({
        'temperature': [20, 21, 22, 100, 21, 20, 22, 21, 23, 22],
        'humidity': [60, 61, 62, 63, 64, 0, 61, 62, 63, 64]
    })
    
    dataframes = {'sensor_data': df}
    
    calc_configs = [
        {
            'name': 'anomalies',
            'dataframe': 'sensor_data',
            'calculator': 'anomaly_calc',
            'columns': ['temperature', 'humidity'],
            'method': 'iqr',
            'threshold': 1.5
        }
    ]
    
    results = calculation_service.calculate_parallel(dataframes, calc_configs)
    
    # 結果確認
    assert 'anomalies' in results
    assert 'temperature' in results['anomalies']
    assert 'humidity' in results['anomalies']
    
    # 異常値が検出されている
    assert results['anomalies']['temperature']['outlier_count'] > 0
    assert results['anomalies']['humidity']['outlier_count'] > 0
```

### ステップ6: 動作確認

```bash
# ユニットテスト実行
pytest tests/unit/adapters/test_anomaly_detector.py -v

# 統合テスト実行
pytest tests/integration/test_custom_calculator.py -v

# ドライラン
python src/main.py --dry-run --debug
```

### ステップ7: 通知フォーマット調整

異常値検出結果を通知に含める場合、FormattingServiceを調整:

**src/services/formatting_service.py** を編集:

```python
def format_calculation_results(self, results, config):
    # ...既存コード...
    
    # 異常値検出結果がある場合
    if 'anomalies' in results:
        anomaly_section = {
            'activityTitle': '🚨 異常値検出',
            'facts': []
        }
        
        for column, stats in results['anomalies'].items():
            if stats['outlier_count'] > 0:
                anomaly_section['facts'].append({
                    'name': f'{column}',
                    'value': f"{stats['outlier_count']}件 ({stats['outlier_percentage']:.1f}%)"
                })
        
        if anomaly_section['facts']:
            message_card['sections'].append(anomaly_section)
```

## 高度な例: 機械学習モデル統合

### 予測モデルの統合

```python
class PredictionCalculator(CalculatorAdapter):
    """時系列予測計算エンジン"""
    
    def __init__(self):
        # 事前学習済みモデルをロード
        self.model = self._load_model()
    
    def _load_model(self):
        """モデルロード"""
        import joblib
        return joblib.load('models/forecasting_model.pkl')
    
    def calculate_statistics(self, df, config):
        """予測実行"""
        # 特徴量エンジニアリング
        features = self._prepare_features(df)
        
        # 予測
        predictions = self.model.predict(features)
        
        return {
            'predictions': predictions.tolist(),
            'forecast_period': config.get('forecast_days', 7)
        }
```

## チェックリスト

- [ ] 計算アダプター実装
- [ ] ファクトリに登録
- [ ] pipeline.yml に計算設定追加
- [ ] ユニットテスト作成・実行
- [ ] 統合テスト実行
- [ ] 通知フォーマット調整（必要に応じて）
- [ ] ドライランで動作確認
- [ ] 本番デプロイ
- [ ] Teamsでレポート確認

## 参考資料

- [Pandasアダプター実装](../src/adapters/calculator/pandas_calculator.py)
- [計算アダプター基底クラス](../src/adapters/calculator/base.py)
- [計算サービス](../src/services/calculation_service.py)
