"""
設定ローダーモジュール

YAMLファイルから設定を読み込み、シークレットと統合します。
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime, timedelta

from src.utils.secrets_manager import get_secrets_manager

logger = logging.getLogger(__name__)


class ConfigLoader:
    """設定ローダークラス

    YAML設定ファイルを読み込み、シークレットマネージャーと統合して
    完全な設定を提供します。
    """

    def __init__(self, config_path: str):
        """
        Args:
            config_path: パイプライン設定ファイルのパス
        """
        self.config_path = Path(config_path)
        self.secrets_manager = get_secrets_manager()
        self.config: Dict[str, Any] = {}

    def load(self) -> Dict[str, Any]:
        """設定ファイルを読み込む

        Returns:
            Dict[str, Any]: 読み込まれた設定

        Raises:
            FileNotFoundError: 設定ファイルが見つからない場合
            yaml.YAMLError: YAML解析エラー
        """
        if not self.config_path.exists():
            raise FileNotFoundError(f"設定ファイルが見つかりません: {self.config_path}")

        logger.info(f"📖 設定ファイルを読み込み中: {self.config_path}")

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self.config = yaml.safe_load(f)

            logger.info(f"✓ 設定ファイル読み込み成功: {self.config_path.name}")
            return self.config

        except yaml.YAMLError as e:
            logger.error(f"✗ YAML解析エラー: {e}")
            raise

    def get_database_configs(self) -> List[Dict[str, Any]]:
        """データベース設定リストを取得（シークレット統合済み）

        Returns:
            List[Dict[str, Any]]: データベース設定リスト
        """
        if not self.config:
            self.load()

        db_configs = []

        for db_def in self.config.get('databases', []):
            db_id = db_def['id']
            db_type = db_def['type']

            # シークレットから認証情報取得
            try:
                connection = self.secrets_manager.get_secret(f'databases.{db_id}')

                db_config = {
                    'id': db_id,
                    'type': db_type,
                    'connection': connection,
                    # オプション設定
                    'description': db_def.get('description', ''),
                    'read_only': db_def.get('read_only', True),
                    'connection_pool_size': db_def.get('connection_pool_size', 5),
                    'timeout': db_def.get('timeout', 30),
                }

                db_configs.append(db_config)
                logger.debug(f"  - DB設定読み込み: {db_id} ({db_type})")

            except KeyError as e:
                logger.error(
                    f"✗ データベース '{db_id}' のシークレットが見つかりません: {e}"
                )
                raise

        logger.info(f"✓ {len(db_configs)} 個のデータベース設定を読み込みました")
        return db_configs

    def get_query_configs(self) -> List[Dict[str, Any]]:
        """クエリ設定リストを取得

        日付パラメータのテンプレート展開も行います。

        Returns:
            List[Dict[str, Any]]: クエリ設定リスト
        """
        if not self.config:
            self.load()

        query_configs = []

        for query_def in self.config.get('queries', []):
            # クエリファイル読み込み
            query_file = query_def.get('query_file')
            if query_file:
                query_content = self._load_query_file(query_file)
            else:
                query_content = query_def.get('query', '')

            # パラメータのテンプレート展開
            params = query_def.get('params', {})
            expanded_params = self._expand_params(params)

            query_config = {
                'name': query_def['name'],
                'database_id': query_def['database_id'],
                'query': query_content,
                'params': expanded_params,
            }

            query_configs.append(query_config)
            logger.debug(f"  - クエリ設定読み込み: {query_def['name']}")

        logger.info(f"✓ {len(query_configs)} 個のクエリ設定を読み込みました")
        return query_configs

    def get_calculator_configs(self) -> Dict[str, Dict[str, Any]]:
        """計算エンジン設定を取得

        Returns:
            Dict[str, Dict[str, Any]]: 計算エンジン設定
        """
        if not self.config:
            self.load()

        calculators = self.config.get('calculators', {})
        logger.debug(f"✓ {len(calculators)} 個の計算エンジン設定を読み込みました")
        return calculators

    def get_calculation_configs(self) -> List[Dict[str, Any]]:
        """計算設定リストを取得

        Returns:
            List[Dict[str, Any]]: 計算設定リスト
        """
        if not self.config:
            self.load()

        calculations = self.config.get('calculations', [])
        logger.debug(f"✓ {len(calculations)} 個の計算設定を読み込みました")
        return calculations

    def get_notifier_configs(self) -> Dict[str, Dict[str, Any]]:
        """通知先設定を取得（シークレット統合済み）

        Returns:
            Dict[str, Dict[str, Any]]: 通知先設定
        """
        if not self.config:
            self.load()

        notifier_configs = {}

        for name, notifier_def in self.config.get('notifiers', {}).items():
            notifier_type = notifier_def['type']

            # シークレットから認証情報取得
            try:
                secret_config = self.secrets_manager.get_secret(f'notifiers.{name}')

                notifier_config = {
                    'type': notifier_type,
                    **secret_config,  # webhook_url等をマージ
                }

                notifier_configs[name] = notifier_config
                logger.debug(f"  - 通知先設定読み込み: {name} ({notifier_type})")

            except KeyError as e:
                logger.warning(
                    f"⚠️  通知先 '{name}' のシークレットが見つかりません: {e}"
                )

        logger.info(f"✓ {len(notifier_configs)} 個の通知先設定を読み込みました")
        return notifier_configs

    def get_notification_channels(self) -> List[str]:
        """通知チャネルリストを取得

        Returns:
            List[str]: 通知チャネル名のリスト
        """
        if not self.config:
            self.load()

        channels = self.config.get('notification_channels', [])
        return channels

    def _load_query_file(self, query_file_path: str) -> str:
        """外部クエリファイルを読み込む

        Args:
            query_file_path: クエリファイルのパス

        Returns:
            str: クエリ内容
        """
        # 相対パスの場合、設定ファイルからの相対パスとして解決
        query_path = Path(query_file_path)

        if not query_path.is_absolute():
            query_path = self.config_path.parent / query_path

        if not query_path.exists():
            raise FileNotFoundError(f"クエリファイルが見つかりません: {query_path}")

        with open(query_path, 'r', encoding='utf-8') as f:
            content = yaml.safe_load(f)

        # query キーからSQL文を取得
        if isinstance(content, dict) and 'query' in content:
            return content['query']
        else:
            raise ValueError(f"クエリファイル形式エラー: 'query' キーが必要です: {query_path}")

    def _expand_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """パラメータテンプレートを展開

        {{ today }}, {{ today - 7days }} などのテンプレートを展開します。

        Args:
            params: パラメータ辞書

        Returns:
            Dict[str, Any]: 展開されたパラメータ
        """
        expanded = {}
        today = datetime.now().date()

        for key, value in params.items():
            if isinstance(value, str) and '{{' in value and '}}' in value:
                # テンプレート展開
                expanded_value = self._expand_date_template(value, today)
                expanded[key] = expanded_value
            else:
                expanded[key] = value

        return expanded

    def _expand_date_template(self, template: str, reference_date: datetime.date) -> str:
        """日付テンプレートを展開

        Args:
            template: テンプレート文字列（例: "{{ today - 7days }}"）
            reference_date: 基準日

        Returns:
            str: 展開された日付文字列（YYYY-MM-DD形式）
        """
        # {{ }} を除去
        template_content = template.strip().replace('{{', '').replace('}}', '').strip()

        # 'today' を基準日に置換
        if template_content == 'today':
            return reference_date.strftime('%Y-%m-%d')

        # 'today - Ndays' パターン
        if 'today -' in template_content or 'today +' in template_content:
            parts = template_content.split()
            if len(parts) == 3:
                operator = parts[1]  # '-' or '+'
                offset_str = parts[2]  # '7days', '1week', etc.

                # オフセット解析
                offset_days = self._parse_time_offset(offset_str)

                if operator == '-':
                    result_date = reference_date - timedelta(days=offset_days)
                elif operator == '+':
                    result_date = reference_date + timedelta(days=offset_days)
                else:
                    raise ValueError(f"不明な演算子: {operator}")

                return result_date.strftime('%Y-%m-%d')

        # 未対応のテンプレート
        logger.warning(f"⚠️  未対応のテンプレート: {template}")
        return template

    def _parse_time_offset(self, offset_str: str) -> int:
        """時間オフセット文字列を日数に変換

        Args:
            offset_str: オフセット文字列（例: '7days', '1week'）

        Returns:
            int: 日数
        """
        offset_str = offset_str.lower()

        if 'day' in offset_str:
            return int(offset_str.replace('days', '').replace('day', ''))
        elif 'week' in offset_str:
            weeks = int(offset_str.replace('weeks', '').replace('week', ''))
            return weeks * 7
        elif 'month' in offset_str:
            months = int(offset_str.replace('months', '').replace('month', ''))
            return months * 30  # 概算
        else:
            raise ValueError(f"未対応のオフセット形式: {offset_str}")
