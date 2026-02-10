#!/usr/bin/env python3
"""
暗号化キー生成スクリプト

Fernetで使用する暗号化キーを生成します。
生成されたキーは.envファイルのENCRYPTION_KEY変数に設定してください。
"""

from cryptography.fernet import Fernet
import sys


def generate_key():
    """Fernet暗号化キーを生成"""
    key = Fernet.generate_key()
    return key.decode('utf-8')


def main():
    print("=" * 60)
    print("Fernet暗号化キー生成")
    print("=" * 60)
    print()

    # キー生成
    key = generate_key()

    print("✓ 暗号化キーが生成されました:")
    print()
    print(f"  {key}")
    print()
    print("=" * 60)
    print("次のステップ:")
    print("=" * 60)
    print()
    print("1. .envファイルに以下を追加してください:")
    print()
    print(f"   ENCRYPTION_KEY={key}")
    print()
    print("2. または、以下のコマンドで自動設定:")
    print()
    print(f"   echo 'ENCRYPTION_KEY={key}' >> .env")
    print()
    print("⚠️  警告:")
    print("  - このキーは絶対にGitコミットしないでください")
    print("  - 本番環境では安全に管理してください")
    print("  - キーを紛失するとシークレットを復号化できなくなります")
    print()

    # オプション: ファイルに保存
    save_to_file = input("キーを .encryption_key ファイルに保存しますか? (y/N): ").strip().lower()

    if save_to_file == 'y':
        with open('.encryption_key', 'w') as f:
            f.write(key)
        print()
        print("✓ キーを .encryption_key に保存しました")
        print("  （このファイルは .gitignore に登録済みです）")
    else:
        print()
        print("キーをメモして .env ファイルに設定してください")

    return 0


if __name__ == '__main__':
    sys.exit(main())
