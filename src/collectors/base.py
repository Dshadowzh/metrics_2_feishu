"""Base collector class for all data sources."""
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, Any, List

from src.utils.logger import logger


class BaseCollector(ABC):
    """Abstract base class for data collectors."""

    def __init__(self, name: str):
        """
        Initialize collector.

        Args:
            name: Collector name for logging
        """
        self.name = name
        self.logger = logger

    @abstractmethod
    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect data for a specific date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with collected metrics

        Raises:
            Exception: If data collection fails
        """
        pass

    def get_yesterday(self) -> str:
        """
        Get yesterday's date in YYYY-MM-DD format.

        Returns:
            Date string for yesterday
        """
        yesterday = datetime.now() - timedelta(days=1)
        return yesterday.strftime("%Y-%m-%d")

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform collected data to Feishu table format.

        Args:
            date: Date string
            data: Collected data dictionary

        Returns:
            Dictionary formatted for Feishu table
        """
        # Base implementation - subclasses can override
        result = {"Date": date}
        result.update(data)
        return result

    def collect_and_transform(self, date: str = None) -> Dict[str, Any]:
        """
        Collect data and transform it to Feishu format.

        Args:
            date: Date string in YYYY-MM-DD format. If None, uses yesterday.

        Returns:
            Dictionary formatted for Feishu table
        """
        if date is None:
            date = self.get_yesterday()

        try:
            self.logger.info(f"[{self.name}] Collecting data for {date}")
            data = self.collect(date)
            transformed = self.transform_to_feishu_format(date, data)
            self.logger.info(f"[{self.name}] Successfully collected data for {date}")
            return transformed
        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect data for {date}: {e}")
            raise

    def validate_config(self) -> bool:
        """
        Validate that required configuration is available.

        Returns:
            True if configuration is valid, False otherwise
        """
        # Default implementation - subclasses should override
        return True

    def is_available(self) -> bool:
        """
        Check if this collector can be used.

        Returns:
            True if collector is properly configured, False otherwise
        """
        try:
            return self.validate_config()
        except Exception as e:
            self.logger.warning(f"[{self.name}] Configuration validation failed: {e}")
            return False
