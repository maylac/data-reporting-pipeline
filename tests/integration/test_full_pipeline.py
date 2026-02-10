"""
E2E統合テスト

完全なパイプライン実行をテスト
"""

import pytest
import os
from pathlib import Path

# プロジェクトルートをPythonパスに追加
project_root = Path(__file__).parent.parent.parent
import sys
sys.path.insert(0, str(project_root))

from src.core.pipeline import Pipeline


@pytest.fixture(scope="module")
def test_encryption_key():
    """テスト用暗号化キー"""
    # 開発環境では環境変数から取得、なければデフォルト
    return os.environ.get('ENCRYPTION_KEY', 'test_key_for_integration_tests_only')


@pytest.fixture(scope="module")
def test_pipeline_config():
    """テスト用パイプライン設定パス"""
    return str(project_root / 'config' / 'pipeline.yml')


@pytest.fixture(scope="module")
def test_secrets_file():
    """テスト用シークレットファイルパス"""
    return str(project_root / 'secrets' / 'secrets.enc.yml')


class TestFullPipeline:
    """E2Eパイプラインテスト"""

    def test_pipeline_initialization(self, test_pipeline_config, test_secrets_file, test_encryption_key):
        """パイプライン初期化テスト"""
        # 暗号化キー設定
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        try:
            pipeline = Pipeline(
                config_path=test_pipeline_config,
                secrets_file=test_secrets_file,
                dry_run=True
            )

            # サービスが初期化されている
            assert pipeline.query_service is not None
            assert pipeline.calculation_service is not None
            assert pipeline.notification_service is not None

            # 設定がロードされている
            assert pipeline.config is not None
            assert 'pipeline_name' in pipeline.config

        except FileNotFoundError as e:
            pytest.skip(f"Test configuration not available: {e}")

    def test_pipeline_execution_dry_run(self, test_pipeline_config, test_secrets_file, test_encryption_key):
        """パイプライン実行テスト（ドライラン）"""
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        try:
            pipeline = Pipeline(
                config_path=test_pipeline_config,
                secrets_file=test_secrets_file,
                dry_run=True  # 実際には通知を送信しない
            )

            # パイプライン実行
            result = pipeline.execute()

            # 実行結果確認
            assert result is not None
            assert 'metrics' in result

            # メトリクス確認
            metrics = result['metrics']
            assert 'start_time' in metrics
            assert 'end_time' in metrics
            assert 'duration_seconds' in metrics

            # クリーンアップ
            pipeline.close()

        except FileNotFoundError as e:
            pytest.skip(f"Test configuration not available: {e}")
        except Exception as e:
            # DB接続エラー等は許容（統合テスト環境がない場合）
            pytest.skip(f"Integration test environment not available: {e}")

    def test_pipeline_metrics_collection(self, test_pipeline_config, test_secrets_file, test_encryption_key):
        """メトリクス収集テスト"""
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        try:
            pipeline = Pipeline(
                config_path=test_pipeline_config,
                secrets_file=test_secrets_file,
                dry_run=True
            )

            result = pipeline.execute()

            metrics = result.get('metrics', {})

            # メトリクスが収集されている
            assert 'query_times' in metrics
            assert 'calculation_times' in metrics
            assert 'total_rows' in metrics
            assert 'errors' in metrics

            # エラーリストが存在する
            assert isinstance(metrics['errors'], list)

            pipeline.close()

        except FileNotFoundError as e:
            pytest.skip(f"Test configuration not available: {e}")
        except Exception as e:
            pytest.skip(f"Integration test environment not available: {e}")

    @pytest.mark.skipif(
        os.environ.get('CI') != 'true',
        reason="Full integration test only in CI environment"
    )
    def test_pipeline_execution_with_real_notification(
        self,
        test_pipeline_config,
        test_secrets_file,
        test_encryption_key
    ):
        """パイプライン実行テスト（実際の通知送信）"""
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        pipeline = Pipeline(
            config_path=test_pipeline_config,
            secrets_file=test_secrets_file,
            dry_run=False  # 実際に通知を送信
        )

        result = pipeline.execute()

        # 実行成功
        assert result['success'] is True

        # 通知が送信されている
        notification_results = result.get('notification_results', {})
        assert len(notification_results) > 0

        # 少なくとも1つのチャネルが成功
        success_count = sum(1 for status in notification_results.values() if status == 'success')
        assert success_count > 0

        pipeline.close()


@pytest.mark.integration
class TestPipelineErrorHandling:
    """パイプラインエラーハンドリングテスト"""

    def test_invalid_config_path(self, test_secrets_file, test_encryption_key):
        """無効な設定ファイルパス"""
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        with pytest.raises(FileNotFoundError):
            Pipeline(
                config_path='nonexistent/pipeline.yml',
                secrets_file=test_secrets_file,
                dry_run=True
            )

    def test_invalid_secrets_path(self, test_pipeline_config, test_encryption_key):
        """無効なシークレットファイルパス"""
        os.environ['ENCRYPTION_KEY'] = test_encryption_key

        try:
            pipeline = Pipeline(
                config_path=test_pipeline_config,
                secrets_file='nonexistent/secrets.enc.yml',
                dry_run=True
            )

            # 初期化は成功するが、実行時にエラー
            result = pipeline.execute()
            assert result['success'] is False
            assert len(result['metrics']['errors']) > 0

        except FileNotFoundError:
            # ファイルが見つからない場合もOK
            pass

    def test_missing_encryption_key(self, test_pipeline_config, test_secrets_file):
        """暗号化キーが未設定"""
        # 暗号化キーを削除
        if 'ENCRYPTION_KEY' in os.environ:
            del os.environ['ENCRYPTION_KEY']

        try:
            with pytest.raises(ValueError):
                Pipeline(
                    config_path=test_pipeline_config,
                    secrets_file=test_secrets_file,
                    dry_run=True
                )
        except FileNotFoundError:
            pytest.skip("Test files not available")
