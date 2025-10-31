"""Sync manager to orchestrate data collection and syncing to Feishu."""
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from src.feishu_sheets_client import FeishuSheetsClient
from src.collectors.google_analytics import GoogleAnalyticsCollector
from src.collectors.slack import SlackCollector
from src.collectors.github import GitHubCollector
from src.collectors.pypistats import PyPIStatsCollector
from src.collectors.linkedin import LinkedInCollector
from src.utils.config import Config
from src.utils.logger import logger


class SyncManager:
    """Manager for coordinating data collection and syncing to Feishu."""

    COLLECTORS = {
        "google_analytics": GoogleAnalyticsCollector,
        "slack": SlackCollector,
        "github": GitHubCollector,
        "pypistats": PyPIStatsCollector,
        "linkedin": LinkedInCollector,
    }

    # Expected metric fields in order (matching spreadsheet columns)
    METRIC_FIELDS = [
        "docs.datus.ai_views",
        "datus.ai_views",
        "slack_members",
        "slack_channels",
        "github_stars",
        "github_forks",
        "pypi_downloads",
        "linkedin_followers",
    ]

    def __init__(self):
        """Initialize sync manager."""
        self.feishu_client = FeishuSheetsClient(
            Config.FEISHU_SPREADSHEET_TOKEN,
            Config.FEISHU_SHEET_ID
        )
        self.collectors = {}
        self._initialize_collectors()

    def _initialize_collectors(self):
        """Initialize all available collectors."""
        for name, collector_class in self.COLLECTORS.items():
            try:
                collector = collector_class()
                if collector.is_available():
                    self.collectors[name] = collector
                    logger.info(f"Initialized collector: {name}")
                else:
                    logger.warning(f"Collector {name} is not available (missing config)")
            except Exception as e:
                logger.warning(f"Failed to initialize collector {name}: {e}")

    def _transform_to_ordered_metrics(self, merged_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform merged data into ordered metrics dict matching spreadsheet columns.

        Args:
            merged_data: Dictionary containing all metrics (may include Date field)

        Returns:
            Ordered dictionary with only metric fields in expected order
        """
        ordered_metrics = {}
        for field in self.METRIC_FIELDS:
            # Use 0 as default for missing metrics
            ordered_metrics[field] = merged_data.get(field, 0)
        return ordered_metrics

    def get_available_collectors(self) -> List[str]:
        """
        Get list of available collector names.

        Returns:
            List of collector names that are properly configured
        """
        return list(self.collectors.keys())

    def collect_from_source(self, source: str, date: str = None) -> Optional[Dict[str, Any]]:
        """
        Collect data from a specific source.

        Args:
            source: Source name (e.g., 'github', 'slack')
            date: Date string in YYYY-MM-DD format. If None, uses yesterday.

        Returns:
            Collected and transformed data dictionary, or None on failure
        """
        if source not in self.collectors:
            logger.error(f"Collector not available: {source}")
            return None

        collector = self.collectors[source]

        try:
            data = collector.collect_and_transform(date)
            return data
        except Exception as e:
            logger.error(f"Failed to collect from {source}: {e}")
            return None

    def sync_source(self, source: str, date: str = None) -> bool:
        """
        Collect data from a source and sync to Feishu.

        Args:
            source: Source name
            date: Date string in YYYY-MM-DD format. If None, uses yesterday.

        Returns:
            True if successful, False otherwise
        """
        if date is None:
            date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        logger.info(f"Starting sync for source: {source}")

        # Collect data
        data = self.collect_from_source(source, date)
        if data is None:
            logger.error(f"Failed to collect data from {source}")
            return False

        # Transform to ordered metrics
        ordered_metrics = self._transform_to_ordered_metrics(data)

        # Sync to Feishu Sheets
        try:
            self.feishu_client.upsert_metrics_row(date, ordered_metrics, date_column="A")
            logger.info(f"Successfully synced {source} data to Feishu for {date}")
            return True
        except Exception as e:
            logger.error(f"Failed to sync {source} to Feishu: {e}")
            return False

    def sync_all_sources(self, date: str = None) -> Dict[str, bool]:
        """
        Collect and sync data from all available sources.

        Args:
            date: Date string in YYYY-MM-DD format. If None, uses yesterday.

        Returns:
            Dictionary mapping source names to success status
        """
        if date is None:
            date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        logger.info(f"Starting sync for all sources for date: {date}")

        results = {}

        # Collect all data first
        all_data = {}
        for source in self.collectors:
            data = self.collect_from_source(source, date)
            if data:
                all_data[source] = data
                results[source] = True
            else:
                results[source] = False

        # Merge all collected data into a single record
        if all_data:
            merged_data = {}

            for source, data in all_data.items():
                # Remove Date field if present (not needed in metrics)
                data_copy = {k: v for k, v in data.items() if k != "Date"}
                merged_data.update(data_copy)

            # Transform to ordered metrics
            ordered_metrics = self._transform_to_ordered_metrics(merged_data)

            # Sync to Feishu Sheets
            try:
                self.feishu_client.upsert_metrics_row(date, ordered_metrics, date_column="A")
                logger.info(f"Successfully synced all data to Feishu for {date}")
            except Exception as e:
                logger.error(f"Failed to sync merged data to Feishu: {e}")
                # Mark all as failed
                results = {source: False for source in results}

        return results

    def sync_sources(self, sources: List[str], date: str = None) -> Dict[str, bool]:
        """
        Sync specific sources to Feishu.

        Args:
            sources: List of source names to sync
            date: Date string in YYYY-MM-DD format. If None, uses yesterday.

        Returns:
            Dictionary mapping source names to success status
        """
        if date is None:
            date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        logger.info(f"Starting sync for sources: {sources} for date: {date}")

        results = {}

        # Collect data from specified sources
        all_data = {}
        for source in sources:
            if source not in self.collectors:
                logger.warning(f"Skipping unavailable source: {source}")
                results[source] = False
                continue

            data = self.collect_from_source(source, date)
            if data:
                all_data[source] = data
                results[source] = True
            else:
                results[source] = False

        # Merge collected data
        if all_data:
            merged_data = {}

            for source, data in all_data.items():
                data_copy = {k: v for k, v in data.items() if k != "Date"}
                merged_data.update(data_copy)

            # Transform to ordered metrics
            ordered_metrics = self._transform_to_ordered_metrics(merged_data)

            # Sync to Feishu Sheets
            try:
                self.feishu_client.upsert_metrics_row(date, ordered_metrics, date_column="A")
                logger.info(f"Successfully synced selected sources to Feishu for {date}")
            except Exception as e:
                logger.error(f"Failed to sync to Feishu: {e}")
                results = {source: False for source in results}

        return results

    def get_sync_summary(self, results: Dict[str, bool]) -> str:
        """
        Generate a summary of sync results.

        Args:
            results: Dictionary of source names to success status

        Returns:
            Summary string
        """
        total = len(results)
        successful = sum(1 for success in results.values() if success)
        failed = total - successful

        summary = f"Sync Summary: {successful}/{total} successful"
        if failed > 0:
            failed_sources = [source for source, success in results.items() if not success]
            summary += f", {failed} failed ({', '.join(failed_sources)})"

        return summary
