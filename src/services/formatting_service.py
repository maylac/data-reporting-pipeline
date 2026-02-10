"""
フォーマットサービスモジュール

計算結果をTeams Adaptive Cardsなどの通知形式にフォーマットします。
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
import pandas as pd

logger = logging.getLogger(__name__)


class FormattingService:
    """フォーマットサービス

    計算結果を各種通知フォーマットに変換します。
    """

    def __init__(self, config: Dict[str, Any] = None):
        """
        Args:
            config: フォーマット設定
        """
        self.config = config or {}

    def format_for_teams(
        self,
        calculation_results: Dict[str, Dict[str, Any]],
        metadata: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Teams Adaptive Card形式にフォーマット

        Args:
            calculation_results: 計算結果辞書
            metadata: メタデータ（タイトル、日付等）

        Returns:
            Dict[str, Any]: Teams MessageCard JSON
        """
        metadata = metadata or {}

        # タイトル生成
        title = self._generate_title(metadata)

        # テーマカラー
        theme_color = metadata.get('theme_color', '0078D4')  # Microsoft Blue

        # セクション生成
        sections = []

        # サマリーセクション
        summary_section = self._create_summary_section(calculation_results)
        if summary_section:
            sections.append(summary_section)

        # 詳細セクション
        for calc_name, calc_result in calculation_results.items():
            detail_section = self._create_detail_section(calc_name, calc_result)
            if detail_section:
                sections.append(detail_section)

        # MessageCard生成
        message_card = {
            '@type': 'MessageCard',
            '@context': 'https://schema.org/extensions',
            'summary': title,
            'themeColor': theme_color,
            'title': title,
            'sections': sections
        }

        logger.info(f"✓ Teamsメッセージ生成: {len(sections)} セクション")
        return message_card

    def _generate_title(self, metadata: Dict[str, Any]) -> str:
        """タイトルを生成

        Args:
            metadata: メタデータ

        Returns:
            str: タイトル
        """
        # テンプレートからタイトル生成
        title_template = self.config.get('title_template', 'データレポート - {{ date }}')

        # 日付置換
        today = datetime.now().strftime('%Y-%m-%d')
        title = title_template.replace('{{ date }}', today)

        # カスタムタイトル
        if 'title' in metadata:
            title = metadata['title']

        return title

    def _create_summary_section(
        self,
        calculation_results: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """サマリーセクションを作成

        Args:
            calculation_results: 計算結果

        Returns:
            Dict[str, Any]: サマリーセクション
        """
        facts = []

        # 総計算数
        total_calcs = len(calculation_results)
        facts.append({
            'name': '📊 総計算数',
            'value': f'{total_calcs} 件'
        })

        # 総カラム数
        total_columns = sum(
            len(result) for result in calculation_results.values()
            if isinstance(result, dict) and 'error' not in result
        )
        facts.append({
            'name': '📈 総カラム数',
            'value': f'{total_columns} カラム'
        })

        # 実行時刻
        facts.append({
            'name': '⏰ 実行時刻',
            'value': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })

        return {
            'activityTitle': '**サマリー**',
            'facts': facts
        }

    def _create_detail_section(
        self,
        calc_name: str,
        calc_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """詳細セクションを作成

        Args:
            calc_name: 計算名
            calc_result: 計算結果

        Returns:
            Dict[str, Any]: 詳細セクション
        """
        # エラーチェック
        if 'error' in calc_result:
            return {
                'activityTitle': f'❌ **{calc_name}**',
                'text': f'エラー: {calc_result["error"]}'
            }

        facts = []

        # 各カラムの統計情報
        for column, stats in calc_result.items():
            if not isinstance(stats, dict):
                continue

            # 主要統計値のみ表示（最大値、最小値、平均値）
            fact_value = self._format_column_stats(stats)
            facts.append({
                'name': f'📊 {column}',
                'value': fact_value
            })

        if not facts:
            return None

        return {
            'activityTitle': f'**{calc_name}**',
            'facts': facts[:self.config.get('max_facts_per_section', 5)]  # 最大表示数制限
        }

    def _format_column_stats(self, stats: Dict[str, Any]) -> str:
        """カラム統計を文字列フォーマット

        Args:
            stats: 統計情報

        Returns:
            str: フォーマットされた文字列
        """
        parts = []

        # 平均値
        if 'avg' in stats and stats['avg'] is not None:
            parts.append(f"平均: {stats['avg']:.2f}")

        # 最大値
        if 'max' in stats and stats['max'] is not None:
            parts.append(f"最大: {stats['max']:.2f}")

        # 最小値
        if 'min' in stats and stats['min'] is not None:
            parts.append(f"最小: {stats['min']:.2f}")

        # 標準偏差
        if 'std' in stats and stats['std'] is not None:
            parts.append(f"標準偏差: {stats['std']:.2f}")

        return ' | '.join(parts) if parts else '(データなし)'

    def create_table_section(
        self,
        df: pd.DataFrame,
        title: str = 'データテーブル',
        max_rows: int = 10
    ) -> Dict[str, Any]:
        """DataFrameをテーブルセクションに変換

        Args:
            df: DataFrame
            title: テーブルタイトル
            max_rows: 最大行数

        Returns:
            Dict[str, Any]: テーブルセクション
        """
        if df.empty:
            return {
                'activityTitle': title,
                'text': '(データなし)'
            }

        # 行数制限
        display_df = df.head(max_rows)

        # Markdownテーブル生成
        table_md = self._dataframe_to_markdown(display_df)

        text = table_md
        if len(df) > max_rows:
            text += f'\n\n_(全 {len(df)} 行中 {max_rows} 行を表示)_'

        return {
            'activityTitle': title,
            'text': text
        }

    def _dataframe_to_markdown(self, df: pd.DataFrame) -> str:
        """DataFrameをMarkdownテーブルに変換

        Args:
            df: DataFrame

        Returns:
            str: Markdownテーブル
        """
        # ヘッダー
        header = '| ' + ' | '.join(str(col) for col in df.columns) + ' |'
        separator = '| ' + ' | '.join(['---'] * len(df.columns)) + ' |'

        # データ行
        rows = []
        for _, row in df.iterrows():
            row_str = '| ' + ' | '.join(str(val) for val in row.values) + ' |'
            rows.append(row_str)

        return '\n'.join([header, separator] + rows)

    def format_for_slack(
        self,
        calculation_results: Dict[str, Dict[str, Any]],
        metadata: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Slack Block Kit形式にフォーマット（将来拡張用）

        Args:
            calculation_results: 計算結果
            metadata: メタデータ

        Returns:
            Dict[str, Any]: Slack Block Kit JSON
        """
        # TODO: 将来実装
        logger.warning("Slackフォーマットは未実装です")
        return {
            'text': 'データレポート',
            'blocks': []
        }
