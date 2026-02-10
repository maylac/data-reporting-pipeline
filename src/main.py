#!/usr/bin/env python3
"""
データレポーティングパイプライン - メインエントリーポイント

PostgreSQLからデータ取得 → 統計計算 → Teams通知を自動実行
"""

import sys
import argparse
import logging
from pathlib import Path
from datetime import datetime
import json

# プロジェクトルートをPythonパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core.pipeline import Pipeline
from src.utils.logger import setup_logging


def parse_arguments():
    """コマンドライン引数パース"""
    parser = argparse.ArgumentParser(
        description='データレポーティングパイプライン',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  # デフォルト設定で実行
  python src/main.py

  # 特定のパイプライン設定を指定
  python src/main.py --pipeline config/pipeline_weekly.yml

  # ドライラン（通知を実際に送信しない）
  python src/main.py --dry-run

  # デバッグモード
  python src/main.py --debug

  # JSON形式で結果出力
  python src/main.py --output-json results.json
        """
    )

    parser.add_argument(
        '--pipeline',
        type=str,
        default='config/pipeline.yml',
        help='パイプライン設定ファイルパス (デフォルト: config/pipeline.yml)'
    )

    parser.add_argument(
        '--secrets',
        type=str,
        default='secrets/secrets.enc.yml',
        help='シークレットファイルパス (デフォルト: secrets/secrets.enc.yml)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='ドライランモード（通知を実際に送信しない）'
    )

    parser.add_argument(
        '--debug',
        action='store_true',
        help='デバッグモード（詳細ログ出力）'
    )

    parser.add_argument(
        '--log-level',
        type=str,
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='ログレベル (デフォルト: INFO)'
    )

    parser.add_argument(
        '--log-file',
        type=str,
        help='ログファイルパス（指定しない場合は標準出力のみ）'
    )

    parser.add_argument(
        '--output-json',
        type=str,
        help='実行結果をJSONファイルに出力するパス'
    )

    parser.add_argument(
        '--version',
        action='version',
        version='data-reporting-pipeline 1.0.0'
    )

    return parser.parse_args()


def print_banner():
    """起動バナー表示"""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║  Data Reporting Pipeline                                  ║
║  PostgreSQL → Statistics → Teams Notification             ║
╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_summary(result: dict, duration: float):
    """実行サマリー表示"""
    print()
    print("=" * 60)
    print("実行サマリー")
    print("=" * 60)

    metrics = result.get('metrics', {})

    print(f"実行時間: {duration:.2f}秒")
    print(f"取得行数: {metrics.get('total_rows', 0)}行")

    if result.get('success'):
        print("ステータス: ✓ 成功")
    else:
        print("ステータス: ✗ 失敗")

    # クエリ実行時間
    query_times = metrics.get('query_times', {})
    if query_times:
        print()
        print("クエリ実行:")
        for name, time in query_times.items():
            print(f"  {name}: {time:.2f}秒")

    # 計算実行時間
    calc_times = metrics.get('calculation_times', {})
    if calc_times:
        print()
        print("統計計算:")
        for name, time in calc_times.items():
            print(f"  {name}: {time:.2f}秒")

    # 通知結果
    notif_results = result.get('notification_results', {})
    if notif_results and not notif_results.get('dry_run'):
        print()
        print("通知送信:")
        for channel, status in notif_results.items():
            icon = "✓" if status == "success" else "✗"
            print(f"  {icon} {channel}: {status}")

    # エラー
    errors = metrics.get('errors', [])
    if errors:
        print()
        print("エラー:")
        for error in errors:
            print(f"  ✗ {error}")

    print("=" * 60)


def save_results_json(result: dict, output_path: str):
    """実行結果をJSONファイルに保存"""
    try:
        # DataFrameを辞書に変換
        def convert_to_serializable(obj):
            """JSON シリアライズ可能な形式に変換"""
            if hasattr(obj, 'to_dict'):
                return obj.to_dict()
            elif hasattr(obj, 'isoformat'):
                return obj.isoformat()
            return str(obj)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False, default=convert_to_serializable)

        print(f"\n✓ 実行結果を保存しました: {output_path}")

    except Exception as e:
        print(f"\n✗ 結果の保存に失敗しました: {e}")


def main():
    """メインエントリーポイント"""
    # 引数パース
    args = parse_arguments()

    # バナー表示
    print_banner()

    # ログ設定
    log_level = logging.DEBUG if args.debug else getattr(logging, args.log_level)
    setup_logging(
        level=log_level,
        log_file=args.log_file
    )

    logger = logging.getLogger(__name__)

    # 実行情報表示
    logger.info(f"Pipeline configuration: {args.pipeline}")
    logger.info(f"Secrets file: {args.secrets}")
    logger.info(f"Timestamp: {datetime.now().isoformat()}")

    if args.dry_run:
        logger.info("⚠️  DRY RUN MODE - Notifications will not be sent")

    print()

    # パイプライン実行
    exit_code = 0
    result = None

    try:
        # パイプライン初期化
        pipeline = Pipeline(
            config_path=args.pipeline,
            secrets_file=args.secrets,
            dry_run=args.dry_run
        )

        # 実行
        start_time = datetime.now()
        result = pipeline.execute()
        end_time = datetime.now()

        duration = (end_time - start_time).total_seconds()

        # サマリー表示
        print_summary(result, duration)

        # 結果をJSON保存
        if args.output_json:
            save_results_json(result, args.output_json)

        # クリーンアップ
        pipeline.close()

        # 終了コード設定
        if not result.get('success'):
            exit_code = 1

    except FileNotFoundError as e:
        logger.error(f"✗ ファイルが見つかりません: {e}")
        logger.info("")
        logger.info("設定ファイルを確認してください:")
        logger.info(f"  - パイプライン設定: {args.pipeline}")
        logger.info(f"  - シークレット: {args.secrets}")
        exit_code = 2

    except ValueError as e:
        logger.error(f"✗ 設定エラー: {e}")
        logger.info("")
        logger.info("設定ファイルの内容を確認してください。")
        exit_code = 3

    except KeyboardInterrupt:
        logger.warning("")
        logger.warning("✗ ユーザーによって中断されました")
        exit_code = 130

    except Exception as e:
        logger.error(f"✗ 予期しないエラーが発生しました: {e}", exc_info=args.debug)
        logger.info("")
        logger.info("詳細なログは --debug オプションで確認できます:")
        logger.info(f"  python src/main.py --debug")
        exit_code = 1

    # 終了メッセージ
    print()
    if exit_code == 0:
        logger.info("✓ パイプラインが正常に完了しました")
    else:
        logger.error(f"✗ パイプラインが終了しました（終了コード: {exit_code}）")

    return exit_code


if __name__ == '__main__':
    sys.exit(main())
