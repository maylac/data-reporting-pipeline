"""
Microsoft Teams通知アダプター

Teams Webhookを使用した通知実装。
Adaptive Cardsフォーマット対応、リトライロジック付き。
"""

import time
import logging
from typing import Dict, Any
import requests

from .base import NotifierAdapter, NotificationError

logger = logging.getLogger(__name__)


class TeamsNotifier(NotifierAdapter):
    """Microsoft Teams通知実装

    Teams Incoming Webhookを使用してメッセージを送信します。
    """

    def __init__(self):
        """初期化"""
        self.timeout = 10  # リクエストタイムアウト（秒）
        self.max_retries = 3  # 最大リトライ回数
        self.retry_delay = 2.0  # リトライ間隔（秒）

    def send(self, payload: Dict[str, Any]) -> bool:
        """Teams通知を送信

        Args:
            payload: 通知ペイロード
                必須: webhook_url, message
                オプション: max_retries, retry_delay

        Returns:
            bool: 送信成功の場合True

        Raises:
            NotificationError: 送信に失敗した場合
        """
        webhook_url = payload.get('webhook_url')
        message = payload.get('message')

        if not webhook_url:
            raise NotificationError("webhook_urlが指定されていません")

        if not message:
            raise NotificationError("messageが指定されていません")

        # 設定上書き（オプション）
        max_retries = payload.get('max_retries', self.max_retries)
        retry_delay = payload.get('retry_delay', self.retry_delay)

        # リトライロジック
        last_exception = None

        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    f"Teams通知送信中 ({attempt}/{max_retries}): "
                    f"{webhook_url[:50]}..."
                )

                # HTTP POST（CLAUDE.mdパターン準拠）
                response = requests.post(
                    webhook_url,
                    json=message,
                    headers={'Content-Type': 'application/json'},
                    timeout=self.timeout
                )

                # レスポンス確認
                if response.status_code == 200:
                    logger.info(
                        f"✓ Teams通知送信成功 "
                        f"(status={response.status_code})"
                    )
                    return True
                else:
                    logger.warning(
                        f"✗ Teams通知送信失敗 "
                        f"(status={response.status_code}): {response.text}"
                    )
                    last_exception = NotificationError(
                        f"HTTP {response.status_code}: {response.text}"
                    )

            except requests.exceptions.Timeout as e:
                last_exception = e
                logger.warning(
                    f"✗ Teams通知タイムアウト (試行 {attempt}/{max_retries}): {e}"
                )

            except requests.exceptions.RequestException as e:
                last_exception = e
                logger.warning(
                    f"✗ Teams通知リクエストエラー (試行 {attempt}/{max_retries}): {e}"
                )

            # リトライ待機
            if attempt < max_retries:
                logger.info(f"  {retry_delay}秒後に再試行します...")
                time.sleep(retry_delay)

        # 全リトライ失敗
        error_msg = f"Teams通知に{max_retries}回失敗しました"
        logger.error(f"✗ {error_msg}")
        raise NotificationError(error_msg) from last_exception

    def validate_config(self, config: Dict[str, Any]) -> bool:
        """設定を検証

        Args:
            config: 通知設定

        Returns:
            bool: 設定が有効な場合True
        """
        # webhook_urlの存在確認
        if 'webhook_url' not in config:
            logger.error("設定検証失敗: webhook_urlが存在しません")
            return False

        webhook_url = config['webhook_url']

        # URL形式確認
        if not isinstance(webhook_url, str):
            logger.error("設定検証失敗: webhook_urlが文字列ではありません")
            return False

        if not webhook_url.startswith('https://'):
            logger.error("設定検証失敗: webhook_urlがHTTPSではありません")
            return False

        # Teams Webhook URLパターン確認（office.com/webhook/）
        if 'office.com/webhook/' not in webhook_url and 'office365.com/webhook/' not in webhook_url:
            logger.warning(
                "⚠️  webhook_urlが標準的なTeams Webhook URLパターンと一致しません"
            )

        logger.debug("✓ 設定検証成功")
        return True

    def get_notifier_info(self) -> Dict[str, Any]:
        """通知アダプター情報を取得

        Returns:
            Dict[str, Any]: アダプター情報
        """
        return {
            'name': 'teams',
            'type': 'webhook',
            'description': 'Microsoft Teams Incoming Webhook',
            'features': [
                'message_cards',
                'adaptive_cards',
                'retry_logic',
                'timeout_control'
            ],
            'settings': {
                'timeout': self.timeout,
                'max_retries': self.max_retries,
                'retry_delay': self.retry_delay
            }
        }

    def create_simple_message(self, title: str, text: str, theme_color: str = '0078D4') -> Dict[str, Any]:
        """シンプルなMessageCardを作成

        Args:
            title: メッセージタイトル
            text: メッセージ本文
            theme_color: テーマカラー（16進数、デフォルト: Microsoft Blue）

        Returns:
            Dict[str, Any]: MessageCard JSON
        """
        return {
            '@type': 'MessageCard',
            '@context': 'https://schema.org/extensions',
            'summary': title,
            'themeColor': theme_color,
            'title': title,
            'text': text
        }

    def create_adaptive_card(
        self,
        title: str,
        sections: list[Dict[str, Any]],
        theme_color: str = '0078D4'
    ) -> Dict[str, Any]:
        """Adaptive Cardを作成

        Args:
            title: カードタイトル
            sections: セクションリスト
            theme_color: テーマカラー

        Returns:
            Dict[str, Any]: MessageCard with sections
        """
        return {
            '@type': 'MessageCard',
            '@context': 'https://schema.org/extensions',
            'summary': title,
            'themeColor': theme_color,
            'title': title,
            'sections': sections
        }

    def create_fact_section(self, facts: list[tuple[str, str]], title: str = None) -> Dict[str, Any]:
        """Factセクションを作成

        Args:
            facts: (名前, 値) のタプルリスト
            title: セクションタイトル（オプション）

        Returns:
            Dict[str, Any]: Factセクション
        """
        section = {
            'facts': [
                {'name': name, 'value': value}
                for name, value in facts
            ]
        }

        if title:
            section['activityTitle'] = title

        return section
