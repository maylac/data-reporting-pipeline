"""
通知アダプター抽象基底クラス

全ての通知実装の共通インターフェースを定義します。
"""

from abc import ABC, abstractmethod
from typing import Dict, Any


class NotifierAdapter(ABC):
    """通知アダプター抽象基底クラス

    新しい通知チャネル（Slack, Email等）を追加する場合は、
    このクラスを継承して実装します。
    """

    @abstractmethod
    def send(self, payload: Dict[str, Any]) -> bool:
        """通知を送信

        Args:
            payload: 通知ペイロード
                実装により異なりますが、一般的に以下を含みます:
                - message: メッセージ本文
                - title: タイトル
                - webhook_url: Webhook URL（Teams, Slack等）
                - その他チャネル固有の設定

        Returns:
            bool: 送信成功の場合True、失敗の場合False

        Raises:
            NotificationError: 送信に失敗した場合
        """
        pass

    @abstractmethod
    def validate_config(self, config: Dict[str, Any]) -> bool:
        """設定を検証

        Args:
            config: 通知設定

        Returns:
            bool: 設定が有効な場合True
        """
        pass

    @abstractmethod
    def get_notifier_info(self) -> Dict[str, Any]:
        """通知アダプター情報を取得

        Returns:
            Dict[str, Any]: アダプター情報（名前、種別等）
        """
        pass


class NotificationError(Exception):
    """通知エラー"""
    pass
