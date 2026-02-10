"""
ロギング設定

構造化ロギング（structlog）を使用したロギング設定。
JSON形式での出力、ログローテーションに対応。
"""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Optional
import structlog


def setup_logging(
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    json_logs: bool = False,
    log_dir: str = 'logs'
):
    """
    ロギング設定

    Args:
        level: ログレベル (logging.DEBUG, logging.INFO等)
        log_file: ログファイルパス（Noneの場合は標準出力のみ）
        json_logs: JSON形式でログ出力するか
        log_dir: ログディレクトリ
    """
    # ログディレクトリ作成
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    # ルートロガー設定
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # 既存のハンドラーをクリア
    root_logger.handlers.clear()

    # フォーマッター設定
    if json_logs:
        # JSON形式
        formatter = logging.Formatter(
            '{"timestamp": "%(asctime)s", "level": "%(levelname)s", '
            '"logger": "%(name)s", "message": "%(message)s"}'
        )
    else:
        # 人間が読みやすい形式
        formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

    # 標準出力ハンドラー
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # ファイルハンドラー（指定された場合）
    if log_file:
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    # アプリケーションログファイル（常に作成）
    app_log_file = log_path / 'app.log'
    app_handler = logging.handlers.RotatingFileHandler(
        app_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    app_handler.setLevel(level)
    app_handler.setFormatter(formatter)
    root_logger.addHandler(app_handler)

    # エラーログファイル（ERROR以上のみ）
    error_log_file = log_path / 'error.log'
    error_handler = logging.handlers.RotatingFileHandler(
        error_log_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    root_logger.addHandler(error_handler)

    # 外部ライブラリのログレベル調整
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)

    # structlog設定
    configure_structlog(json_logs)


def configure_structlog(json_logs: bool = False):
    """
    structlog設定

    Args:
        json_logs: JSON形式で出力するか
    """
    processors = [
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]

    if json_logs:
        # JSON形式
        processors.append(structlog.processors.JSONRenderer())
    else:
        # 人間が読みやすい形式
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """
    ロガー取得（structlog）

    Args:
        name: ロガー名

    Returns:
        structlogロガーインスタンス
    """
    return structlog.get_logger(name)


class LoggerContext:
    """
    ログコンテキストマネージャー

    with文で使用し、一時的にコンテキスト情報を追加

    使用例:
        with LoggerContext(pipeline_id='abc123', database='postgres1'):
            logger.info("query_executed", rows=100)
        # ログ出力: {..., "pipeline_id": "abc123", "database": "postgres1", "event": "query_executed", "rows": 100}
    """

    def __init__(self, **context):
        self.context = context
        self.logger = None

    def __enter__(self):
        self.logger = structlog.get_logger()
        self.logger = self.logger.bind(**self.context)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


def log_performance(func):
    """
    パフォーマンス計測デコレーター

    関数の実行時間をログ出力

    使用例:
        @log_performance
        def execute_query(query):
            ...
    """
    import time
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        start_time = time.time()

        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time

            logger.info(
                "function_executed",
                function=func.__name__,
                duration_seconds=duration,
                success=True
            )

            return result

        except Exception as e:
            duration = time.time() - start_time

            logger.error(
                "function_failed",
                function=func.__name__,
                duration_seconds=duration,
                error=str(e),
                success=False
            )

            raise

    return wrapper


# ログレベル定数（外部から使用）
DEBUG = logging.DEBUG
INFO = logging.INFO
WARNING = logging.WARNING
ERROR = logging.ERROR
CRITICAL = logging.CRITICAL
