"""
シークレットマネージャーのユニットテスト
"""

import pytest
import tempfile
import os
from pathlib import Path
from cryptography.fernet import Fernet

from src.utils.secrets_manager import SecretsManager, DevModeSecretsManager, get_secrets_manager


class TestSecretsManager:
    """SecretsManagerクラスのテスト"""

    @pytest.fixture
    def temp_secrets_file(self, tmp_path):
        """一時シークレットファイル"""
        return tmp_path / "secrets.enc.yml"

    @pytest.fixture
    def test_key(self):
        """テスト用暗号化キー"""
        return Fernet.generate_key().decode('utf-8')

    @pytest.fixture
    def sample_secrets(self):
        """サンプルシークレットデータ"""
        return {
            'databases': {
                'postgres1': {
                    'host': 'localhost',
                    'port': 5432,
                    'database': 'testdb',
                    'user': 'testuser',
                    'password': 'testpass123'
                }
            },
            'notifiers': {
                'teams': {
                    'webhook_url': 'https://example.com/webhook'
                }
            }
        }

    def test_init_with_key(self, test_key):
        """キーを指定して初期化"""
        manager = SecretsManager(key=test_key)
        assert manager.key == test_key.encode()

    def test_init_with_env_key(self, test_key, monkeypatch):
        """環境変数からキーを読み込み"""
        monkeypatch.setenv('ENCRYPTION_KEY', test_key)
        manager = SecretsManager()
        assert manager.key == test_key.encode()

    def test_init_without_key_raises_error(self, monkeypatch):
        """キーが設定されていない場合エラー"""
        monkeypatch.delenv('ENCRYPTION_KEY', raising=False)
        with pytest.raises(ValueError, match="暗号化キーが見つかりません"):
            SecretsManager()

    def test_encrypt_and_decrypt_secrets(self, test_key, sample_secrets, temp_secrets_file):
        """シークレットの暗号化と復号化"""
        manager = SecretsManager(key=test_key)

        # 暗号化
        manager.encrypt_secrets(sample_secrets, str(temp_secrets_file))
        assert temp_secrets_file.exists()

        # 復号化
        decrypted = manager.decrypt_secrets(str(temp_secrets_file))
        assert decrypted == sample_secrets

    def test_get_secret_nested(self, test_key, sample_secrets, temp_secrets_file):
        """ネストされたシークレット取得"""
        manager = SecretsManager(key=test_key)
        manager.encrypt_secrets(sample_secrets, str(temp_secrets_file))

        # ドット記法でアクセス
        password = manager.get_secret('databases.postgres1.password', str(temp_secrets_file))
        assert password == 'testpass123'

        webhook = manager.get_secret('notifiers.teams.webhook_url', str(temp_secrets_file))
        assert webhook == 'https://example.com/webhook'

    def test_get_secret_not_found(self, test_key, sample_secrets, temp_secrets_file):
        """存在しないシークレット取得でエラー"""
        manager = SecretsManager(key=test_key)
        manager.encrypt_secrets(sample_secrets, str(temp_secrets_file))

        with pytest.raises(KeyError, match="シークレットが見つかりません"):
            manager.get_secret('databases.nonexistent.password', str(temp_secrets_file))

    def test_decrypt_with_wrong_key_raises_error(self, sample_secrets, temp_secrets_file):
        """間違ったキーで復号化するとエラー"""
        # 正しいキーで暗号化
        correct_key = Fernet.generate_key().decode('utf-8')
        manager1 = SecretsManager(key=correct_key)
        manager1.encrypt_secrets(sample_secrets, str(temp_secrets_file))

        # 間違ったキーで復号化
        wrong_key = Fernet.generate_key().decode('utf-8')
        manager2 = SecretsManager(key=wrong_key)

        with pytest.raises(Exception):  # cryptography.fernet.InvalidToken
            manager2.decrypt_secrets(str(temp_secrets_file))


class TestDevModeSecretsManager:
    """DevModeSecretsManagerクラスのテスト"""

    @pytest.fixture
    def temp_plain_secrets(self, tmp_path):
        """一時平文シークレットファイル"""
        import yaml

        secrets_file = tmp_path / "secrets.yml"
        secrets = {
            'databases': {
                'postgres1': {
                    'password': 'devpass123'
                }
            }
        }

        with open(secrets_file, 'w') as f:
            yaml.dump(secrets, f)

        return secrets_file

    def test_get_secret_from_plain_file(self, temp_plain_secrets):
        """平文ファイルからシークレット取得"""
        manager = DevModeSecretsManager()
        password = manager.get_secret('databases.postgres1.password', str(temp_plain_secrets))
        assert password == 'devpass123'

    def test_get_secret_file_not_found(self):
        """ファイルが存在しない場合エラー"""
        manager = DevModeSecretsManager()
        with pytest.raises(FileNotFoundError):
            manager.get_secret('databases.postgres1.password', 'nonexistent.yml')


class TestGetSecretsManager:
    """get_secrets_manager関数のテスト"""

    def test_returns_secrets_manager_by_default(self, monkeypatch):
        """デフォルトでSecretsManagerを返す"""
        monkeypatch.setenv('ENCRYPTION_KEY', Fernet.generate_key().decode('utf-8'))
        monkeypatch.setenv('DEV_MODE', 'false')

        manager = get_secrets_manager()
        assert isinstance(manager, SecretsManager)

    def test_returns_dev_mode_manager_when_enabled(self, monkeypatch):
        """DEV_MODE=trueの場合DevModeSecretsManagerを返す"""
        monkeypatch.setenv('DEV_MODE', 'true')

        manager = get_secrets_manager()
        assert isinstance(manager, DevModeSecretsManager)
