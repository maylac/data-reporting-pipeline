# データレポーティングパイプライン - Docker Image
# cron対応、本番環境用

FROM python:3.11-slim

# cronとPostgreSQLクライアントをインストール
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    cron \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# 作業ディレクトリ
WORKDIR /app

# 依存関係インストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコピー
COPY src/ ./src/
COPY config/ ./config/
COPY secrets/ ./secrets/
COPY scripts/ ./scripts/

# ログディレクトリ作成
RUN mkdir -p /app/logs

# 非rootユーザー作成
RUN useradd -m -u 1000 reporter && \
    chown -R reporter:reporter /app

# cronログファイル作成
RUN touch /app/logs/cron.log && \
    chown reporter:reporter /app/logs/cron.log

# デフォルトコマンド（手動実行用）
CMD ["python", "src/main.py"]
