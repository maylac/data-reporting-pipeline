#!/usr/bin/env python3
"""
シークレット復号化スクリプト（テスト用）

secrets/secrets.enc.yml を復号化して内容を表示します。
このスクリプトは暗号化が正しく行われたかを確認するためのものです。
"""

import sys
from pathlib import Path
import argparse

# プロジェクトルートをPythonパスに追加
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.secrets_manager import SecretsManager
import yaml
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description='シークレット復号化ツール（テスト用）')
    parser.add_argument(
        '--secrets-file',
        default='secrets/secrets.enc.yml',
        help='暗号化されたシークレットファイルのパス (デフォルト: secrets/secrets.enc.yml)'
    )
    parser.add_argument(
        '--key-path',
        type=str,
        help='暗号化キーの取得パス（例: databases.postgres1.password）'
    )
    parser.add_argument(
        '--show-passwords',
        action='store_true',
        help='パスワードを表示（デフォルトはマスク）'
    )
    args = parser.parse_args()

    print("=" * 60)
    print("シークレット復号化テスト")
    print("=" * 60)
    print()

    # ファイルパス
    secrets_file = project_root / args.secrets_file

    # 入力ファイル確認
    if not secrets_file.exists():
        logger.error(f"✗ 暗号化シークレットファイルが見つかりません: {secrets_file}")
        logger.info("")
        logger.info("まずシークレットを暗号化してください:")
        logger.info("  python scripts/encrypt_secrets.py")
        logger.info("")
        return 1

    # 復号化マネージャー初期化
    try:
        manager = SecretsManager()
        logger.info("✓ 暗号化マネージャーを初期化")
        print()
    except ValueError as e:
        logger.error(f"✗ {e}")
        logger.info("")
        logger.info("ENCRYPTION_KEY 環境変数を設定してください:")
        logger.info("  export ENCRYPTION_KEY=<your-encryption-key>")
        logger.info("")
        logger.info("または .env ファイルに記載:")
        logger.info("  echo 'ENCRYPTION_KEY=<your-encryption-key>' > .env")
        logger.info("")
        return 1

    # 特定のキーパスが指定されている場合
    if args.key_path:
        try:
            logger.info(f"🔓 キーパスを取得中: {args.key_path}")
            value = manager.get_secret(args.key_path, str(secrets_file))
            print()
            logger.info(f"✓ 取得成功:")

            # パスワードフィールドの場合はマスク
            if not args.show_passwords and ('password' in args.key_path.lower() or 'secret' in args.key_path.lower() or 'key' in args.key_path.lower()):
                logger.info(f"  {args.key_path}: ********** (マスク済み)")
                logger.info("")
                logger.info("実際の値を表示するには --show-passwords オプションを使用してください")
            else:
                logger.info(f"  {args.key_path}: {value}")

            return 0
        except Exception as e:
            logger.error(f"✗ 取得エラー: {e}")
            return 1

    # 全体を復号化
    try:
        logger.info(f"🔓 復号化中: {secrets_file}")
        decrypted = manager.decrypt_secrets(str(secrets_file))
        print()

        logger.info("=" * 60)
        logger.info("✓ 復号化成功")
        logger.info("=" * 60)
        print()

        # 復号化された内容を表示（パスワードはマスク）
        logger.info("復号化された内容:")
        print()

        def mask_sensitive_fields(obj, show_passwords=False):
            """再帰的にパスワードフィールドをマスク"""
            if isinstance(obj, dict):
                masked = {}
                for key, value in obj.items():
                    if not show_passwords and key.lower() in ['password', 'secret', 'api_key', 'token', 'webhook_url']:
                        masked[key] = "**********"
                    else:
                        masked[key] = mask_sensitive_fields(value, show_passwords)
                return masked
            elif isinstance(obj, list):
                return [mask_sensitive_fields(item, show_passwords) for item in obj]
            else:
                return obj

        masked_secrets = mask_sensitive_fields(decrypted, args.show_passwords)
        print(yaml.dump(masked_secrets, allow_unicode=True, default_flow_style=False, sort_keys=False))

        if not args.show_passwords:
            logger.info("⚠️  パスワードとWebhook URLはマスクされています")
            logger.info("実際の値を表示するには --show-passwords オプションを使用してください")
            print()

        # 統計情報
        logger.info("統計:")
        if 'databases' in decrypted:
            logger.info(f"  データベース: {len(decrypted['databases'])} 個")
        if 'notifiers' in decrypted:
            logger.info(f"  通知先: {len(decrypted['notifiers'])} 個")

        return 0

    except Exception as e:
        logger.error(f"✗ 復号化エラー: {e}")
        logger.info("")
        logger.info("暗号化キーが正しいか確認してください。")
        logger.info("secrets.enc.yml を暗号化した時と同じ ENCRYPTION_KEY を使用する必要があります。")
        return 1


if __name__ == '__main__':
    sys.exit(main())
