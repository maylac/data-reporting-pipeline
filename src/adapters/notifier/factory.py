"""
通知アダプターファクトリ

設定に基づいて適切な通知アダプターインスタンスを生成します。
"""

import logging
from typing import Dict, Type

from .base import NotifierAdapter
from .teams_notifier import TeamsNotifier

logger = logging.getLogger(__name__)


class NotifierFactory:
    """通知アダプターファクトリ

    ファクトリパターンを使用して、通知種別に応じた
    アダプターを生成します。
    """

    # 登録されている通知アダプター
    _notifiers: Dict[str, Type[NotifierAdapter]] = {
        'teams': TeamsNotifier,
        # 将来の拡張:
        # 'slack': SlackNotifier,
        # 'email': EmailNotifier,
        # 'discord': DiscordNotifier,
        # 'webhook': GenericWebhookNotifier,
    }

    @classmethod
    def create(cls, notifier_type: str) -> NotifierAdapter:
        """通知アダプターを生成

        Args:
            notifier_type: 通知種別 ('teams', 'slack', 等)

        Returns:
            NotifierAdapter: 通知アダプター

        Raises:
            ValueError: サポートされていない通知種別の場合

        Example:
            >>> factory = NotifierFactory()
            >>> notifier = factory.create('teams')
            >>> notifier.send({...})
        """
        # 小文字に正規化
        notifier_type_normalized = notifier_type.lower().strip()

        # アダプタークラスを取得
        notifier_class = cls._notifiers.get(notifier_type_normalized)

        if not notifier_class:
            supported_types = ', '.join(cls._notifiers.keys())
            raise ValueError(
                f"サポートされていない通知種別です: {notifier_type}\n"
                f"サポート種別: {supported_types}"
            )

        # インスタンス生成
        logger.debug(
            f"通知アダプター生成: {notifier_type} -> {notifier_class.__name__}"
        )
        return notifier_class()

    @classmethod
    def register_notifier(
        cls,
        notifier_type: str,
        notifier_class: Type[NotifierAdapter]
    ) -> None:
        """新しい通知アダプターを登録

        カスタム通知アダプターを追加する場合に使用します。

        Args:
            notifier_type: 通知種別名
            notifier_class: NotifierAdapterを継承したクラス

        Example:
            >>> class MyCustomNotifier(NotifierAdapter):
            ...     pass
            >>> NotifierFactory.register_notifier('custom', MyCustomNotifier)
        """
        if not issubclass(notifier_class, NotifierAdapter):
            raise TypeError(
                f"notifier_classはNotifierAdapterを継承している必要があります: "
                f"{notifier_class}"
            )

        notifier_type_normalized = notifier_type.lower().strip()
        cls._notifiers[notifier_type_normalized] = notifier_class
        logger.info(
            f"✓ 通知アダプター登録: {notifier_type} -> {notifier_class.__name__}"
        )

    @classmethod
    def list_supported_types(cls) -> list[str]:
        """サポートされている通知種別一覧を取得

        Returns:
            list[str]: サポートされている通知種別のリスト
        """
        return sorted(cls._notifiers.keys())
