# シークレット管理ガイド

このディレクトリには、データベース認証情報やWebhook URLなどのシークレット情報を安全に管理するためのファイルが格納されます。

## アーキテクチャ

本システムは3層のシークレット管理アーキテクチャを採用しています：

```
1. 平文シークレット (secrets.yml)
   ↓ 暗号化 (Fernet)
2. 暗号化シークレット (secrets.enc.yml) ← Gitコミット可能
   ↓ 復号化キー
3. 暗号化キー (ENCRYPTION_KEY環境変数) ← 環境変数/Docker Secretsで管理
```

## 初回セットアップ手順

### ステップ1: テンプレートファイルをコピー

```bash
cd /Users/maylac/data-reporting-pipeline
cp secrets/secrets.yml.example secrets/secrets.yml
```

### ステップ2: 社内シークレット情報を記入

\`secrets/secrets.yml\` をテキストエディタで開き、社内で用意されたシークレット情報を記入します：

```yaml
databases:
  postgres1:
    host: "実際のDBホスト名"
    port: 5432
    database: "実際のDB名"
    user: "実際のユーザー名"
    password: "実際のパスワード"  # ここに社内のパスワードを記入

notifiers:
  teams:
    webhook_url: "実際のTeams Webhook URL"  # 社内で取得したWebhook URL
```

**重要**:
- DB接続には読み取り専用ユーザーを使用することを強く推奨します
- パスワードは引用符（\`"\`）で囲んでください
- Webhook URLは完全なURL（\`https://\`から始まる）を記入してください

### ステップ3: 暗号化キーを取得または生成

#### オプションA: 既存の暗号化キーを使用（社内で管理されている場合）

社内で既に暗号化キーが用意されている場合：

```bash
# 環境変数として設定
export ENCRYPTION_KEY="社内で提供された暗号化キー"

# または .env ファイルに記載（.envは.gitignoreに登録済み）
echo "ENCRYPTION_KEY=社内で提供された暗号化キー" > .env
```

#### オプションB: 新規に暗号化キーを生成

社内で暗号化キーがまだ用意されていない場合：

```bash
# 暗号化キー生成スクリプトを実行
python scripts/generate_encryption_key.py

# 出力された暗号化キーを安全に保管してください
# 例: パスワードマネージャー、社内のシークレット管理システム等
```

**警告**:
- 生成された暗号化キーは**必ず安全に保管**してください
- 暗号化キーを紛失すると、暗号化されたシークレットを復号化できなくなります
- 暗号化キーは**Gitにコミットしないでください**

### ステップ4: シークレットを暗号化

```bash
# シークレット暗号化スクリプトを実行
python scripts/encrypt_secrets.py

# 実行結果:
# ✓ Secrets encrypted successfully to: secrets/secrets.enc.yml
# ⚠️  For security, consider deleting secrets/secrets.yml after verification
```

### ステップ5: 暗号化を検証

```bash
# 復号化テスト（正しく暗号化されたか確認）
python scripts/decrypt_secrets.py

# または特定のシークレットを取得
python -c "from src.utils.secrets_manager import SecretsManager; \
           sm = SecretsManager(); \
           print(sm.get_secret('databases.postgres1.host'))"
```

### ステップ6: 平文ファイルを削除（推奨）

暗号化が正常に完了し、検証が完了したら、平文のシークレットファイルを削除します：

```bash
# 平文シークレットファイルを削除
rm secrets/secrets.yml

# または安全な場所に移動（バックアップとして保管）
mv secrets/secrets.yml ~/secure_backup/data-reporting-pipeline-secrets.yml
chmod 600 ~/secure_backup/data-reporting-pipeline-secrets.yml
```

**注意**: \`secrets/secrets.yml\` は \`.gitignore\` に登録されているため、誤ってGitコミットされることはありません。

## ファイル一覧

| ファイル名 | 説明 | Gitコミット |
|-----------|------|------------|
| \`secrets.yml.example\` | テンプレートファイル（プレースホルダー値） | ✅ 可能 |
| \`secrets.yml\` | 平文シークレット（実際の値を記入） | ❌ 禁止 (.gitignore登録済み) |
| \`secrets.enc.yml\` | 暗号化されたシークレット | ✅ 可能（推奨） |
| \`.encryption_key\` | 暗号化キー（ファイルとして保存する場合） | ❌ 禁止 (.gitignore登録済み) |

## 本番環境でのデプロイ

### Docker環境での使用

```bash
# .envファイルに暗号化キーを設定
echo "ENCRYPTION_KEY=your-encryption-key" > .env
chmod 600 .env

# Docker Composeで起動
docker-compose up -d
```

### Docker Secretsを使用する場合（推奨）

```bash
# Docker Secretを作成
echo "your-encryption-key" | docker secret create encryption_key -

# docker-compose.ymlで参照
services:
  reporter:
    secrets:
      - encryption_key
    environment:
      - ENCRYPTION_KEY_FILE=/run/secrets/encryption_key
```

### systemd環境での使用

```bash
# systemdサービスファイルに環境変数を設定
# /etc/systemd/system/data-reporter.service

[Service]
Environment="ENCRYPTION_KEY=your-encryption-key"
```

## シークレットのローテーション（認証情報更新時）

### ステップ1: 新しいシークレット情報を記入

```bash
# テンプレートから再度コピー
cp secrets/secrets.yml.example secrets/secrets.yml

# 新しい認証情報を記入
vim secrets/secrets.yml
```

### ステップ2: 再暗号化

```bash
# 同じ暗号化キーで再暗号化
python scripts/encrypt_secrets.py
```

### ステップ3: Gitコミット

```bash
# 暗号化されたシークレットをコミット
git add secrets/secrets.enc.yml
git commit -m "chore: rotate database credentials"
git push
```

### ステップ4: 古い認証情報を無効化

データベース管理者に連絡し、古いパスワードを無効化します。

## トラブルシューティング

### エラー: "ENCRYPTION_KEY not found"

**原因**: 暗号化キーが環境変数に設定されていません。

**解決方法**:
```bash
# 環境変数を設定
export ENCRYPTION_KEY="your-encryption-key"

# または .env ファイルを作成
echo "ENCRYPTION_KEY=your-encryption-key" > .env
```

### エラー: "cryptography.fernet.InvalidToken"

**原因**:
- 暗号化キーが間違っています
- \`secrets.enc.yml\` が破損しています

**解決方法**:
1. 正しい暗号化キーを確認
2. 必要に応じて \`secrets.yml\` から再暗号化

### エラー: "FileNotFoundError: secrets/secrets.enc.yml"

**原因**: 暗号化されたシークレットファイルが存在しません。

**解決方法**:
```bash
# シークレットを暗号化
python scripts/encrypt_secrets.py
```

## セキュリティベストプラクティス

### ✅ DO（推奨）

- ✅ **読み取り専用DBユーザーを使用**
- ✅ **暗号化キーは環境変数で管理**（Docker Secrets、システム環境変数等）
- ✅ **\`secrets.enc.yml\` をGitコミット**（暗号化済みなので安全）
- ✅ **定期的な認証情報ローテーション**（3ヶ月毎推奨）
- ✅ **暗号化キーは安全に保管**（パスワードマネージャー、社内シークレット管理システム）
- ✅ **最小権限の原則**（必要最小限の権限のみ付与）

### ❌ DON'T（禁止）

- ❌ **平文 \`secrets.yml\` をGitコミット**
- ❌ **\`.env\` ファイルをGitコミット**
- ❌ **暗号化キーをコードにハードコード**
- ❌ **パスワードをログに出力**
- ❌ **本番環境で管理者権限DBユーザー使用**
- ❌ **暗号化キーをSlack/Teams等で共有**（安全なチャネルを使用）

## 関連スクリプト

- \`scripts/generate_encryption_key.py\` - 暗号化キー生成
- \`scripts/encrypt_secrets.py\` - シークレット暗号化
- \`scripts/decrypt_secrets.py\` - シークレット復号化（テスト用）
- \`scripts/rotate_credentials.py\` - 認証情報ローテーション（将来実装予定）

## サポート

シークレット管理に関する質問や問題がある場合は、社内のセキュリティチームまたはインフラチームにお問い合わせください。
