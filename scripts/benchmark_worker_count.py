#!/usr/bin/env python3
"""
並列ワーカー数ベンチマーク

最適な並列ワーカー数を測定
"""

import sys
import time
from pathlib import Path
from typing import List, Dict
import statistics

# プロジェクトルートをPythonパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core.pipeline import Pipeline
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


def run_benchmark(
    config_path: str,
    secrets_file: str,
    worker_counts: List[int],
    iterations: int = 3
) -> Dict[int, Dict[str, float]]:
    """
    ベンチマーク実行

    Args:
        config_path: パイプライン設定
        secrets_file: シークレットファイル
        worker_counts: テストするワーカー数のリスト
        iterations: 各設定での繰り返し回数

    Returns:
        ワーカー数ごとのパフォーマンスメトリクス
    """
    results = {}

    for worker_count in worker_counts:
        logger.info(f"\n{'='*60}")
        logger.info(f"Testing with {worker_count} workers ({iterations} iterations)")
        logger.info(f"{'='*60}")

        durations = []
        query_times = []
        calc_times = []

        for iteration in range(1, iterations + 1):
            logger.info(f"\nIteration {iteration}/{iterations}")

            try:
                # 一時的に設定を変更（worker_count）
                pipeline = Pipeline(
                    config_path=config_path,
                    secrets_file=secrets_file,
                    dry_run=True  # ベンチマークは通知不要
                )

                # パイプライン設定を上書き
                pipeline.config['query_max_workers'] = worker_count
                pipeline.config['calculation_max_workers'] = worker_count

                # 実行
                start_time = time.time()
                result = pipeline.execute()
                duration = time.time() - start_time

                # メトリクス収集
                metrics = result['metrics']
                durations.append(duration)

                if metrics.get('query_times'):
                    query_times.append(sum(metrics['query_times'].values()))

                if metrics.get('calculation_times'):
                    calc_times.append(sum(metrics['calculation_times'].values()))

                logger.info(f"  Duration: {duration:.2f}s")

                pipeline.close()

            except Exception as e:
                logger.error(f"  Error: {e}")
                continue

        # 統計計算
        if durations:
            results[worker_count] = {
                'mean_duration': statistics.mean(durations),
                'median_duration': statistics.median(durations),
                'stdev_duration': statistics.stdev(durations) if len(durations) > 1 else 0,
                'min_duration': min(durations),
                'max_duration': max(durations),
                'mean_query_time': statistics.mean(query_times) if query_times else 0,
                'mean_calc_time': statistics.mean(calc_times) if calc_times else 0,
            }

    return results


def print_results(results: Dict[int, Dict[str, float]]):
    """ベンチマーク結果表示"""
    print("\n" + "="*60)
    print("ベンチマーク結果")
    print("="*60)
    print()

    # テーブルヘッダー
    print(f"{'Workers':<10} {'Mean (s)':<12} {'Median (s)':<12} {'StdDev':<10} {'Min (s)':<10} {'Max (s)':<10}")
    print("-" * 64)

    # 各ワーカー数の結果
    for worker_count in sorted(results.keys()):
        metrics = results[worker_count]
        print(
            f"{worker_count:<10} "
            f"{metrics['mean_duration']:<12.2f} "
            f"{metrics['median_duration']:<12.2f} "
            f"{metrics['stdev_duration']:<10.2f} "
            f"{metrics['min_duration']:<10.2f} "
            f"{metrics['max_duration']:<10.2f}"
        )

    print()

    # 最適なワーカー数を推奨
    best_worker_count = min(results.keys(), key=lambda k: results[k]['mean_duration'])
    best_duration = results[best_worker_count]['mean_duration']

    print("推奨設定:")
    print(f"  最適なワーカー数: {best_worker_count}")
    print(f"  平均実行時間: {best_duration:.2f}秒")
    print()

    # 詳細メトリクス
    print("詳細メトリクス:")
    for worker_count in sorted(results.keys()):
        metrics = results[worker_count]
        print(f"\n  {worker_count} workers:")
        print(f"    クエリ時間: {metrics['mean_query_time']:.2f}秒")
        print(f"    計算時間: {metrics['mean_calc_time']:.2f}秒")
        print(f"    標準偏差: {metrics['stdev_duration']:.2f}秒")


def main():
    import argparse

    parser = argparse.ArgumentParser(description='並列ワーカー数ベンチマーク')
    parser.add_argument(
        '--pipeline',
        type=str,
        default='config/pipeline.yml',
        help='パイプライン設定ファイル'
    )
    parser.add_argument(
        '--secrets',
        type=str,
        default='secrets/secrets.enc.yml',
        help='シークレットファイル'
    )
    parser.add_argument(
        '--workers',
        type=str,
        default='1,2,3,5',
        help='テストするワーカー数（カンマ区切り）'
    )
    parser.add_argument(
        '--iterations',
        type=int,
        default=3,
        help='各設定での繰り返し回数'
    )

    args = parser.parse_args()

    # ワーカー数リスト
    worker_counts = [int(w.strip()) for w in args.workers.split(',')]

    logger.info("並列ワーカー数ベンチマーク開始")
    logger.info(f"テストするワーカー数: {worker_counts}")
    logger.info(f"繰り返し回数: {args.iterations}")
    logger.info("")

    # ベンチマーク実行
    try:
        results = run_benchmark(
            config_path=args.pipeline,
            secrets_file=args.secrets,
            worker_counts=worker_counts,
            iterations=args.iterations
        )

        # 結果表示
        print_results(results)

        return 0

    except KeyboardInterrupt:
        logger.warning("\nベンチマークが中断されました")
        return 130

    except Exception as e:
        logger.error(f"ベンチマーク実行エラー: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
