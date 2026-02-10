"""
シークレット管理モジュール

Fernet対称鍵暗号化を使用してデータベース認証情報、Webhook URLなどの
機密情報を安全に管理します。
"""

import os
import yaml
from pathlib import Path
from typing import Any, Dict
from cryptography.fernet import Fernet
import logging

logger = logging.getLogger(__name__)


class SecretsManager:
    """シークレット暗号化/復号化管理クラス"""

    def __init__(self, key: str = None, key_path: str = None):
        """
        Args:
            key: Base64エンコードされた暗号化キー（環境変数から取得する場合はNone）
            key_path: 暗号化キーファイルのパス（オプション）
        """
        self.key = self._load_key(key, key_path)
        self.cipher = Fernet(self.key)

    def _load_key(self, key: str = None, key_path: str = None) -> bytes:
        """暗号化キーを読み込む

        優先順位:
        1. 引数で渡されたkey
        2. key_pathで指定されたファイル
        3. 環境変数ENCRYPTION_KEY

        Args:
            key: Base64エンコードされた暗号化キー
            key_path: 暗号化キーファイルのパス

        Returns:
            bytes: 暗号化キー

        Raises:
            ValueError: 暗号化キーが見つからない場合
        """
        # 1. 引数で渡されたキー
        if key:
            return key.encode() if isinstance(key, str) else key

        # 2. ファイルから読み込み
        if key_path and Path(key_path).exists():
            with open(key_path, 'rb') as f:
                return f.read()

        # 3. 環境変数から取得
        env_key = os.environ.get('ENCRYPTION_KEY')
        if env_key:
            return env_key.encode()

        # キーが見つからない
        raise ValueError(
            "暗号化キーが見つかりません。以下のいずれかを設定してください:\n"
            "- 環境変数 ENCRYPTION_KEY\n"
            "- 引数 key または key_path\n"
            "キーの生成: python scripts/generate_encryption_key.py"
        )

    def encrypt_secrets(self, secrets: Dict[str, Any], output_path: str) -> None:
        """シークレットを暗号化してファイルに保存

        Args:
            secrets: シークレット辞書
            output_path: 出力ファイルパス (通常は secrets/secrets.enc.yml)
        """
        try:
            # YAML形式にシリアライズ
            yaml_content = yaml.dump(secrets, allow_unicode=True, default_flow_style=False)

            # 暗号化
            encrypted = self.cipher.encrypt(yaml_content.encode('utf-8'))

            # ファイル書き込み
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)

            with open(output_file, 'wb') as f:
                f.write(encrypted)

            logger.info(f"✓ シークレットを暗号化しました: {output_path}")

        except Exception as e:
            logger.error(f"✗ シークレット暗号化エラー: {e}")
            raise

    def decrypt_secrets(self, input_path: str) -> Dict[str, Any]:
        """暗号化されたシークレットファイルを復号化

        Args:
            input_path: 暗号化ファイルパス (通常は secrets/secrets.enc.yml)

        Returns:
            Dict[str, Any]: 復号化されたシークレット辞書

        Raises:
            FileNotFoundError: ファイルが見つからない場合
            cryptography.fernet.InvalidToken: 暗号化キーが正しくない場合
        """
        try:
            input_file = Path(input_path)

            if not input_file.exists():
                raise FileNotFoundError(f"暗号化ファイルが見つかりません: {input_path}")

            # ファイル読み込み
            with open(input_file, 'rb') as f:
                encrypted = f.read()

            # 復号化
            decrypted = self.cipher.decrypt(encrypted)

            # YAMLパース
            secrets = yaml.safe_load(decrypted.decode('utf-8'))

            logger.debug(f"✓ シークレットを復号化しました: {input_path}")
            return secrets

        except Exception as e:
            logger.error(f"✗ シークレット復号化エラー: {e}")
            raise

    def get_secret(self, secret_path: str, secrets_file: str = 'secrets/secrets.enc.yml') -> Any:
        """階層的なシークレットを取得

        ドット記法で階層的なシークレットにアクセスします。
        例: "databases.postgres1.password"

        Args:
            secret_path: ドット区切りのシークレットパス
            secrets_file: シークレットファイルパス

        Returns:
            Any: シークレット値

        Raises:
            KeyError: シークレットが見つからない場合
        """
        secrets = self.decrypt_secrets(secrets_file)

        # ドット記法でネストされた値を取得
        keys = secret_path.split('.')
        value = secrets

        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError) as e:
            raise KeyError(f"シークレットが見つかりません: {secret_path}") from e


class DevModeSecretsManager:
    """開発モード用シークレットマネージャー（暗号化なし）

    開発時のみ使用。平文のsecrets.ymlを直接読み込みます。
    本番環境では絶対に使用しないこと。
    """

    def __init__(self):
        logger.warning("⚠️  開発モード: 暗号化なしのシークレット読み込み")

    def get_secret(self, secret_path: str, secrets_file: str = 'secrets/secrets.yml') -> Any:
        """平文シークレットファイルから値を取得

        Args:
            secret_path: ドット区切りのシークレットパス
            secrets_file: 平文シークレットファイルパス

        Returns:
            Any: シークレット値
        """
        secrets_path = Path(secrets_file)

        if not secrets_path.exists():
            raise FileNotFoundError(
                f"開発モード用シークレットファイルが見つかりません: {secrets_file}"
            )

        with open(secrets_path, 'r', encoding='utf-8') as f:
            secrets = yaml.safe_load(f)

        # ドット記法でネストされた値を取得
        keys = secret_path.split('.')
        value = secrets

        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError) as e:
            raise KeyError(f"シークレットが見つかりません: {secret_path}") from e


def get_secrets_manager() -> SecretsManager | DevModeSecretsManager:
    """適切なシークレットマネージャーインスタンスを取得

    環境変数DEV_MODEの値に応じて、暗号化版または開発版を返します。

    Returns:
        SecretsManager | DevModeSecretsManager: シークレットマネージャー
    """
    dev_mode = os.environ.get('DEV_MODE', 'false').lower() == 'true'

    if dev_mode:
        logger.warning("⚠️  DEV_MODE=true: セキュリティリスクあり（本番環境では使用禁止）")
        return DevModeSecretsManager()
    else:
        return SecretsManager()
