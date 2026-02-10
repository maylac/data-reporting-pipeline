"""
パイプライン実行エンジン

全サービス（Query/Calculation/Notification）を統合し、
設定ファイル駆動で自動実行するエンジン。
"""

from typing import Dict, Any, List, Optional
from pathlib import Path
import time
from datetime import datetime
import logging

from src.core.config_loader import ConfigLoader
from src.utils.secrets_manager import SecretsManager
from src.services.query_service import QueryService
from src.services.calculation_service import CalculationService
from src.services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class PipelineMetrics:
    """パイプライン実行メトリクス"""

    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.query_times = {}
        self.calculation_times = {}
        self.notification_time = None
        self.total_rows = 0
        self.errors = []

    def duration(self) -> float:
        """実行時間（秒）"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0

    def to_dict(self) -> Dict[str, Any]:
        """辞書形式に変換"""
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'duration_seconds': self.duration(),
            'query_times': self.query_times,
            'calculation_times': self.calculation_times,
            'notification_time': self.notification_time,
            'total_rows': self.total_rows,
            'errors': self.errors,
            'success': len(self.errors) == 0
        }


class Pipeline:
    """パイプライン実行エンジン"""

    def __init__(
        self,
        config_path: str,
        secrets_file: str = 'secrets/secrets.enc.yml',
        dry_run: bool = False
    ):
        """
        パイプライン初期化

        Args:
            config_path: パイプライン設定ファイルパス（例: config/pipeline.yml）
            secrets_file: 暗号化シークレットファイルパス
            dry_run: ドライランモード（通知を実際に送信しない）
        """
        self.config_path = Path(config_path)
        self.secrets_file = Path(secrets_file)
        self.dry_run = dry_run
        self.metrics = PipelineMetrics()

        # 設定とシークレットをロード
        logger.info(f"Loading pipeline configuration: {config_path}")
        self.config_loader = ConfigLoader()
        self.config = self.config_loader.load_config(str(self.config_path))

        logger.info(f"Loading secrets: {secrets_file}")
        self.secrets_manager = SecretsManager()

        # サービス初期化
        self._initialize_services()

    def _initialize_services(self):
        """サービス初期化"""
        logger.info("Initializing services...")

        # データベース設定取得
        db_configs = self._get_database_configs()
        self.query_service = QueryService(db_configs)
        logger.info(f"✓ QueryService initialized with {len(db_configs)} databases")

        # 計算エンジン設定取得
        calculator_configs = self.config.get('calculators', {})
        self.calculation_service = CalculationService(calculator_configs)
        logger.info(f"✓ CalculationService initialized with {len(calculator_configs)} calculators")

        # 通知設定取得
        notifier_configs = self._get_notifier_configs()
        self.notification_service = NotificationService(notifier_configs)
        logger.info(f"✓ NotificationService initialized with {len(notifier_configs)} notifiers")

    def _get_database_configs(self) -> List[Dict[str, Any]]:
        """データベース設定取得（認証情報をシークレットから取得）"""
        db_configs = []

        for db_def in self.config.get('databases', []):
            db_id = db_def['id']
            db_type = db_def['type']

            try:
                # シークレットから認証情報取得
                connection = self.secrets_manager.get_secret(
                    f'databases.{db_id}',
                    str(self.secrets_file)
                )

                db_configs.append({
                    'id': db_id,
                    'type': db_type,
                    'connection': connection
                })

                logger.debug(f"Loaded credentials for database: {db_id}")

            except Exception as e:
                logger.error(f"Failed to load credentials for database {db_id}: {e}")
                self.metrics.errors.append(f"DB config error: {db_id} - {e}")

        return db_configs

    def _get_notifier_configs(self) -> Dict[str, Dict[str, Any]]:
        """通知設定取得（Webhook URLをシークレットから取得）"""
        notifier_configs = {}

        for channel in self.config.get('notification_channels', []):
            try:
                # シークレットから通知設定取得
                config = self.secrets_manager.get_secret(
                    f'notifiers.{channel}',
                    str(self.secrets_file)
                )

                # チャネルタイプを推定（teams, slack等）
                notifier_configs[channel] = {
                    'type': channel,  # 'teams', 'slack'等
                    **config
                }

                logger.debug(f"Loaded notifier config: {channel}")

            except Exception as e:
                logger.error(f"Failed to load notifier config for {channel}: {e}")
                self.metrics.errors.append(f"Notifier config error: {channel} - {e}")

        return notifier_configs

    def execute(self) -> Dict[str, Any]:
        """
        パイプライン実行

        Returns:
            実行結果とメトリクス
        """
        self.metrics.start_time = datetime.now()
        pipeline_name = self.config.get('pipeline_name', 'unnamed')

        logger.info("=" * 60)
        logger.info(f"Starting pipeline: {pipeline_name}")
        logger.info(f"Timestamp: {self.metrics.start_time.isoformat()}")
        if self.dry_run:
            logger.info("⚠️  DRY RUN MODE - Notifications will not be sent")
        logger.info("=" * 60)

        try:
            # Step 1: クエリ実行
            query_results = self._execute_queries()

            # Step 2: 統計計算
            calculation_results = self._execute_calculations(query_results)

            # Step 3: 通知送信
            notification_results = self._send_notifications(calculation_results)

            self.metrics.end_time = datetime.now()

            logger.info("=" * 60)
            logger.info(f"✓ Pipeline completed successfully in {self.metrics.duration():.2f}s")
            logger.info("=" * 60)

            return {
                'success': True,
                'query_results': query_results,
                'calculation_results': calculation_results,
                'notification_results': notification_results,
                'metrics': self.metrics.to_dict()
            }

        except Exception as e:
            self.metrics.end_time = datetime.now()
            self.metrics.errors.append(f"Pipeline error: {str(e)}")

            logger.error("=" * 60)
            logger.error(f"✗ Pipeline failed: {e}")
            logger.error("=" * 60)

            # 失敗通知を送信（可能であれば）
            self._send_failure_notification(e)

            return {
                'success': False,
                'error': str(e),
                'metrics': self.metrics.to_dict()
            }

    def _execute_queries(self) -> Dict[str, Any]:
        """Step 1: 複数DBからクエリ実行"""
        logger.info("Step 1/4: Executing queries across multiple databases")

        query_configs = self.config.get('queries', [])
        if not query_configs:
            logger.warning("No queries defined in pipeline configuration")
            return {}

        start_time = time.time()

        try:
            # 並列クエリ実行
            max_workers = self.config.get('query_max_workers', 5)
            results = self.query_service.execute_parallel_queries(
                query_configs,
                max_workers=max_workers
            )

            # メトリクス記録
            duration = time.time() - start_time
            for name, df in results.items():
                rows = len(df) if not df.empty else 0
                self.metrics.total_rows += rows
                self.metrics.query_times[name] = duration / len(query_configs)

                logger.info(f"  ✓ {name}: {rows} rows retrieved ({duration:.2f}s)")

            logger.info(f"✓ Step 1 completed in {duration:.2f}s")
            return results

        except Exception as e:
            logger.error(f"✗ Query execution failed: {e}")
            self.metrics.errors.append(f"Query error: {e}")
            raise

    def _execute_calculations(self, query_results: Dict[str, Any]) -> Dict[str, Any]:
        """Step 2: 統計計算実行"""
        logger.info("Step 2/4: Calculating statistics")

        calc_configs = self.config.get('calculations', [])
        if not calc_configs:
            logger.warning("No calculations defined in pipeline configuration")
            return {}

        start_time = time.time()

        try:
            # 並列計算実行
            max_workers = self.config.get('calculation_max_workers', 3)
            results = self.calculation_service.calculate_parallel(
                query_results,
                calc_configs,
                max_workers=max_workers
            )

            # メトリクス記録
            duration = time.time() - start_time
            for name in results.keys():
                self.metrics.calculation_times[name] = duration / len(calc_configs)
                logger.info(f"  ✓ {name}: completed ({duration:.2f}s)")

            logger.info(f"✓ Step 2 completed in {duration:.2f}s")
            return results

        except Exception as e:
            logger.error(f"✗ Calculation failed: {e}")
            self.metrics.errors.append(f"Calculation error: {e}")
            raise

    def _send_notifications(self, calculation_results: Dict[str, Any]) -> Dict[str, Any]:
        """Step 3: 通知送信"""
        if self.dry_run:
            logger.info("Step 4/4: Sending notifications (DRY RUN - skipped)")
            logger.info("  ⚠️  Notifications not sent in dry run mode")
            return {'dry_run': True}

        logger.info("Step 4/4: Sending notifications")

        channels = self.config.get('notification_channels', [])
        if not channels:
            logger.warning("No notification channels defined")
            return {}

        start_time = time.time()

        try:
            # フォーマット設定取得
            formatting_config = self.config.get('formatting', {})

            # 通知送信
            results = self.notification_service.send_calculation_results(
                calculation_results,
                channels,
                formatting_config=formatting_config,
                pipeline_name=self.config.get('pipeline_name', 'Data Report'),
                execution_time=self.metrics.start_time
            )

            # メトリクス記録
            duration = time.time() - start_time
            self.metrics.notification_time = duration

            for channel, status in results.items():
                if status == 'success':
                    logger.info(f"  ✓ {channel}: notification sent successfully")
                else:
                    logger.error(f"  ✗ {channel}: notification failed ({status})")
                    self.metrics.errors.append(f"Notification failed: {channel}")

            logger.info(f"✓ Step 4 completed in {duration:.2f}s")
            return results

        except Exception as e:
            logger.error(f"✗ Notification failed: {e}")
            self.metrics.errors.append(f"Notification error: {e}")
            raise

    def _send_failure_notification(self, error: Exception):
        """パイプライン失敗時の通知送信"""
        if self.dry_run:
            return

        try:
            logger.info("Sending failure notification...")

            # 簡易的なエラーメッセージを作成
            error_message = {
                'title': '🚨 データレポート生成失敗',
                'sections': [
                    {
                        'activityTitle': 'エラー詳細',
                        'facts': [
                            {'name': 'パイプライン', 'value': self.config.get('pipeline_name', 'Unknown')},
                            {'name': 'エラー', 'value': str(error)},
                            {'name': 'タイムスタンプ', 'value': datetime.now().isoformat()},
                        ]
                    }
                ]
            }

            channels = self.config.get('notification_channels', [])
            if channels:
                # 最初のチャネルにのみ送信（エラー通知の重複を避ける）
                self.notification_service.send_to_multiple_channels(
                    error_message,
                    [channels[0]]
                )

        except Exception as e:
            logger.error(f"Failed to send failure notification: {e}")

    def close(self):
        """リソースクローズ"""
        logger.info("Closing pipeline resources...")

        try:
            self.query_service.close_all()
            logger.info("✓ All database connections closed")
        except Exception as e:
            logger.error(f"Error closing resources: {e}")
