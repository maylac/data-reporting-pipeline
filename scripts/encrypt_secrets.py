#!/usr/bin/env python3
"""
シークレット暗号化スクリプト

secrets/secrets.yml（平文）を読み込み、暗号化して
secrets/secrets.enc.yml に保存します。
"""

import sys
from pathlib import Path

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
    print("=" * 60)
    print("シークレット暗号化")
    print("=" * 60)
    print()

    # ファイルパス
    input_file = project_root / 'secrets' / 'secrets.yml'
    output_file = project_root / 'secrets' / 'secrets.enc.yml'

    # 入力ファイル確認
    if not input_file.exists():
        logger.error(f"✗ 平文シークレットファイルが見つかりません: {input_file}")
        logger.info("")
        logger.info("secrets/secrets.yml を作成してください。")
        logger.info("")
        logger.info("テンプレートからコピー:")
        logger.info("  cp secrets/secrets.yml.example secrets/secrets.yml")
        logger.info("")
        logger.info("その後、secrets/secrets.yml を編集して社内の認証情報を記入してください:")
        logger.info("  - データベースのホスト名、ユーザー名、パスワード")
        logger.info("  - Teams Webhook URL")
        logger.info("")
        logger.info("詳細な手順は secrets/README.md を参照してください。")
        logger.info("")
        return 1

    # シークレット読み込み
    logger.info(f"📖 平文シークレットを読み込み中: {input_file}")
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            secrets = yaml.safe_load(f)

        if not secrets:
            logger.error("✗ シークレットファイルが空です")
            return 1

        logger.info(f"✓ {len(secrets)} 個のトップレベルキーを検出")
        for key in secrets.keys():
            logger.info(f"  - {key}")
        print()

    except Exception as e:
        logger.error(f"✗ ファイル読み込みエラー: {e}")
        return 1

    # 暗号化マネージャー初期化
    try:
        manager = SecretsManager()
        logger.info("✓ 暗号化マネージャーを初期化")
        print()
    except ValueError as e:
        logger.error(f"✗ {e}")
        logger.info("")
        logger.info("暗号化キーを生成してください:")
        logger.info("  python scripts/generate_encryption_key.py")
        return 1

    # 暗号化実行
    try:
        logger.info(f"🔐 暗号化中: {output_file}")
        manager.encrypt_secrets(secrets, str(output_file))
        print()

        logger.info("=" * 60)
        logger.info("✓ シークレットの暗号化が完了しました")
        logger.info("=" * 60)
        print()

        # 次のステップ案内
        logger.info("次のステップ:")
        logger.info("")
        logger.info("1. 暗号化ファイルをGitコミット:")
        logger.info(f"   git add {output_file}")
        logger.info("   git commit -m 'chore: add encrypted secrets'")
        logger.info("")
        logger.info("2. 平文ファイルを削除（重要）:")
        logger.info(f"   rm {input_file}")
        logger.info("")
        logger.info("   または .gitignore で除外（既に設定済み）")
        logger.info("")

        # 復号化テスト
        test = input("復号化テストを実行しますか? (y/N): ").strip().lower()
        if test == 'y':
            print()
            logger.info("🧪 復号化テスト中...")
            try:
                decrypted = manager.decrypt_secrets(str(output_file))
                if decrypted == secrets:
                    logger.info("✓ 復号化テスト成功！シークレットは正しく暗号化されています")
                else:
                    logger.warning("⚠️  復号化されたデータが元のデータと一致しません")
            except Exception as e:
                logger.error(f"✗ 復号化テスト失敗: {e}")

        return 0

    except Exception as e:
        logger.error(f"✗ 暗号化エラー: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
