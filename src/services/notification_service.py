"""
通知サービスモジュール

複数の通知チャネルへメッセージを送信します。
"""

import logging
from typing import Dict, List, Any

from src.adapters.notifier.factory import NotifierFactory
from src.adapters.notifier.base import NotifierAdapter
from src.services.formatting_service import FormattingService

logger = logging.getLogger(__name__)


class NotificationService:
    """通知サービス

    複数の通知チャネル（Teams, Slack等）へメッセージを送信します。
    """

    def __init__(self, notifier_configs: Dict[str, Dict[str, Any]]):
        """
        Args:
            notifier_configs: 通知先設定
                例: {
                    'teams': {
                        'type': 'teams',
                        'webhook_url': 'https://...'
                    },
                    'slack': {
                        'type': 'slack',
                        'webhook_url': 'https://...'
                    }
                }
        """
        self.notifiers: Dict[str, tuple[NotifierAdapter, Dict[str, Any]]] = {}
        self.formatting_service = FormattingService()
        self._initialize_notifiers(notifier_configs)

    def _initialize_notifiers(
        self,
        notifier_configs: Dict[str, Dict[str, Any]]
    ) -> None:
        """通知アダプターを初期化

        Args:
            notifier_configs: 通知先設定
        """
        logger.info(f"通知アダプター初期化中: {len(notifier_configs)} 個")

        for name, config in notifier_configs.items():
            notifier_type = config['type']

            try:
                # ファクトリで通知アダプター生成
                notifier = NotifierFactory.create(notifier_type)

                # 設定検証
                if not notifier.validate_config(config):
                    logger.error(f"✗ 通知先設定が無効です: {name}")
                    continue

                # アダプターと設定を保存
                self.notifiers[name] = (notifier, config)

                logger.info(f"✓ 通知アダプター初期化: {name} ({notifier_type})")

            except Exception as e:
                logger.error(f"✗ 通知アダプター初期化失敗: {name} ({notifier_type}) - {e}")
                # 継続（他の通知先は有効にする）

        logger.info(f"✓ {len(self.notifiers)} 個の通知アダプターを初期化しました")

    def send(
        self,
        channel: str,
        message: Dict[str, Any]
    ) -> bool:
        """単一チャネルに通知を送信

        Args:
            channel: 通知チャネル名
            message: メッセージ（フォーマット済み）

        Returns:
            bool: 送信成功の場合True

        Raises:
            KeyError: 指定されたチャネルが存在しない場合
        """
        if channel not in self.notifiers:
            raise KeyError(f"通知チャネル '{channel}' が見つかりません")

        notifier, config = self.notifiers[channel]

        logger.info(f"通知送信: {channel}")

        try:
            # ペイロード準備
            payload = {
                **config,  # webhook_url等をマージ
                'message': message
            }

            # 送信
            success = notifier.send(payload)

            if success:
                logger.info(f"✓ 通知送信成功: {channel}")
            else:
                logger.warning(f"✗ 通知送信失敗: {channel}")

            return success

        except Exception as e:
            logger.error(f"✗ 通知送信エラー ({channel}): {e}")
            raise

    def send_to_multiple_channels(
        self,
        message: Dict[str, Any],
        channels: List[str],
        ignore_errors: bool = True
    ) -> Dict[str, str]:
        """複数チャネルに通知を送信

        Args:
            message: メッセージ（フォーマット済み）
            channels: 通知チャネル名のリスト
            ignore_errors: エラーを無視して継続するか

        Returns:
            Dict[str, str]: チャネル名: ステータス ('success', 'failed', 'error')
        """
        logger.info(
            f"複数チャネル通知送信開始: {len(channels)} チャネル"
        )

        results = {}

        for channel in channels:
            if channel not in self.notifiers:
                logger.warning(f"✗ 通知チャネル '{channel}' が見つかりません")
                results[channel] = 'not_found'
                continue

            try:
                success = self.send(channel, message)
                results[channel] = 'success' if success else 'failed'

            except Exception as e:
                logger.error(f"✗ 通知送信エラー ({channel}): {e}")
                results[channel] = 'error'

                if not ignore_errors:
                    raise

        # サマリーログ
        success_count = sum(1 for status in results.values() if status == 'success')
        logger.info(
            f"✓ 複数チャネル通知完了: "
            f"{success_count}/{len(channels)} 成功"
        )

        return results

    def send_calculation_results(
        self,
        calculation_results: Dict[str, Dict[str, Any]],
        channels: List[str],
        metadata: Dict[str, Any] = None
    ) -> Dict[str, str]:
        """計算結果を通知

        計算結果を適切にフォーマットして複数チャネルに送信します。

        Args:
            calculation_results: 計算結果
            channels: 通知チャネル名のリスト
            metadata: メタデータ（タイトル、日付等）

        Returns:
            Dict[str, str]: チャネル名: ステータス
        """
        logger.info("計算結果通知準備中...")

        results = {}

        for channel in channels:
            if channel not in self.notifiers:
                logger.warning(f"✗ 通知チャネル '{channel}' が見つかりません")
                results[channel] = 'not_found'
                continue

            notifier, config = self.notifiers[channel]
            notifier_type = config['type']

            try:
                # 通知種別に応じてフォーマット
                if notifier_type == 'teams':
                    message = self.formatting_service.format_for_teams(
                        calculation_results,
                        metadata
                    )
                elif notifier_type == 'slack':
                    message = self.formatting_service.format_for_slack(
                        calculation_results,
                        metadata
                    )
                else:
                    logger.warning(
                        f"⚠️  未対応の通知種別: {notifier_type}、"
                        f"デフォルトフォーマット使用"
                    )
                    message = {'text': str(calculation_results)}

                # 送信
                success = self.send(channel, message)
                results[channel] = 'success' if success else 'failed'

            except Exception as e:
                logger.error(f"✗ 計算結果通知エラー ({channel}): {e}")
                results[channel] = 'error'

        # サマリーログ
        success_count = sum(1 for status in results.values() if status == 'success')
        logger.info(
            f"✓ 計算結果通知完了: {success_count}/{len(channels)} 成功"
        )

        return results

    def get_notifier_info(self, channel: str) -> Dict[str, Any]:
        """通知アダプター情報を取得

        Args:
            channel: 通知チャネル名

        Returns:
            Dict[str, Any]: アダプター情報
        """
        if channel not in self.notifiers:
            raise KeyError(f"通知チャネル '{channel}' が見つかりません")

        notifier, _ = self.notifiers[channel]
        return notifier.get_notifier_info()

    def list_channels(self) -> List[str]:
        """利用可能な通知チャネル一覧を取得

        Returns:
            List[str]: 通知チャネル名のリスト
        """
        return list(self.notifiers.keys())

    def test_notification(self, channel: str) -> bool:
        """テスト通知を送信

        Args:
            channel: 通知チャネル名

        Returns:
            bool: 送信成功の場合True
        """
        logger.info(f"テスト通知送信: {channel}")

        test_message = {
            '@type': 'MessageCard',
            '@context': 'https://schema.org/extensions',
            'summary': 'テスト通知',
            'themeColor': '00FF00',
            'title': '✅ テスト通知',
            'text': 'データレポートパイプラインのテスト通知です。'
        }

        try:
            return self.send(channel, test_message)
        except Exception as e:
            logger.error(f"✗ テスト通知失敗: {e}")
            return False
