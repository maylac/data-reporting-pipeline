# systemd タイマーでの実行方法（Linux環境）

systemdタイマーを使用して、システムレベルでパイプラインをスケジューリングします。

## セットアップ手順

### 1. アプリケーションをシステムディレクトリに配置

```bash
# アプリケーションをコピー
sudo cp -r /path/to/data-reporting-pipeline /opt/data-reporting-pipeline

# 所有権設定
sudo useradd -r -s /bin/bash reporter
sudo chown -R reporter:reporter /opt/data-reporting-pipeline

# ログディレクトリ作成
sudo mkdir -p /var/log/data-reporter
sudo chown reporter:reporter /var/log/data-reporter
```

### 2. systemdサービスファイルをインストール

```bash
# サービスファイルをコピー
sudo cp config/systemd/data-reporter.service /etc/systemd/system/
sudo cp config/systemd/data-reporter.timer /etc/systemd/system/

# 暗号化キーを設定（サービスファイルを編集）
sudo vim /etc/systemd/system/data-reporter.service
# Environment="ENCRYPTION_KEY=YOUR_ENCRYPTION_KEY_HERE" を実際のキーに変更

# systemdリロード
sudo systemctl daemon-reload
```

### 3. タイマーを有効化・起動

```bash
# タイマー有効化（システム起動時に自動起動）
sudo systemctl enable data-reporter.timer

# タイマー起動
sudo systemctl start data-reporter.timer
```

## 確認コマンド

### タイマーステータス確認

```bash
# タイマー一覧
systemctl list-timers --all

# 特定のタイマー確認
systemctl status data-reporter.timer

# 次回実行時刻確認
systemctl list-timers data-reporter.timer
```

### 手動実行（テスト）

```bash
# 手動でサービスを実行
sudo systemctl start data-reporter.service

# 実行ステータス確認
systemctl status data-reporter.service
```

### ログ確認

```bash
# journalログ確認
journalctl -u data-reporter.service -f

# 最新100行
journalctl -u data-reporter.service -n 100

# アプリケーションログ
tail -f /var/log/data-reporter/output.log
tail -f /var/log/data-reporter/error.log
```

## スケジュール変更

### 実行時刻を変更

```bash
# タイマーファイル編集
sudo vim /etc/systemd/system/data-reporter.timer

# OnCalendar行を変更（例: 毎日21時）
OnCalendar=*-*-* 21:00:00

# 変更を反映
sudo systemctl daemon-reload
sudo systemctl restart data-reporter.timer
```

### 実行頻度の例

```ini
# 毎日9時
OnCalendar=*-*-* 09:00:00

# 毎週月曜9時
OnCalendar=Mon *-*-* 09:00:00

# 毎月1日9時
OnCalendar=*-*-01 09:00:00

# 毎時（毎時0分）
OnCalendar=hourly

# 12時間ごと
OnCalendar=*-*-* 00,12:00:00
```

## トラブルシューティング

### タイマーが実行されない

```bash
# タイマーが有効化されているか確認
systemctl is-enabled data-reporter.timer

# タイマーが起動しているか確認
systemctl is-active data-reporter.timer

# タイマーのログ確認
journalctl -u data-reporter.timer -n 50
```

### サービスが失敗する

```bash
# サービスの詳細ステータス確認
systemctl status data-reporter.service -l

# 環境変数確認
sudo systemctl show data-reporter.service | grep Environment

# 手動実行でデバッグ
sudo -u reporter bash
cd /opt/data-reporting-pipeline
export ENCRYPTION_KEY=your-key
python src/main.py --debug
```

## アンインストール

```bash
# タイマー停止・無効化
sudo systemctl stop data-reporter.timer
sudo systemctl disable data-reporter.timer

# サービスファイル削除
sudo rm /etc/systemd/system/data-reporter.service
sudo rm /etc/systemd/system/data-reporter.timer

# systemdリロード
sudo systemctl daemon-reload
```
