"""PyPI package download statistics collector."""
from typing import Dict, Any
import requests

from src.collectors.base import BaseCollector
from src.utils.config import Config


class PyPIStatsCollector(BaseCollector):
    """Collector for PyPI package download statistics."""

    API_BASE = "https://pypistats.org/api"

    def __init__(self):
        """Initialize PyPI stats collector."""
        super().__init__("PyPIStats")
        self.package_name = Config.PYPI_PACKAGE_NAME

    def validate_config(self) -> bool:
        """Validate PyPI configuration."""
        if not self.package_name:
            raise ValueError("PYPI_PACKAGE_NAME is not configured")
        return True

    def _get_recent_downloads(self) -> Dict[str, Any]:
        """
        Get recent download statistics.

        Returns:
            Download statistics dictionary

        Raises:
            Exception: If API request fails
        """
        url = f"{self.API_BASE}/packages/{self.package_name}/recent"

        response = requests.get(url)
        response.raise_for_status()

        return response.json()

    def _get_overall_downloads(self, date: str) -> int:
        """
        Get download count for a specific date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Download count for the date

        Raises:
            Exception: If API request fails
        """
        url = f"{self.API_BASE}/packages/{self.package_name}/overall"

        params = {
            "mirrors": "false"  # Exclude mirror downloads
        }

        response = requests.get(url, params=params)
        response.raise_for_status()

        data = response.json()

        # Find the specific date in the data
        for entry in data.get("data", []):
            if entry.get("date") == date:
                return entry.get("downloads", 0)

        # If date not found, return 0
        self.logger.warning(
            f"[{self.name}] No data found for date {date}, returning 0"
        )
        return 0

    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect PyPI download statistics for specified date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with PyPI download metrics
        """
        try:
            # Get recent stats for context
            recent = self._get_recent_downloads()

            last_day = recent.get("data", {}).get("last_day", 0)
            last_week = recent.get("data", {}).get("last_week", 0)
            last_month = recent.get("data", {}).get("last_month", 0)

            self.logger.info(
                f"[{self.name}] {self.package_name} - "
                f"Last day: {last_day}, Last week: {last_week}, Last month: {last_month}"
            )

            # Get specific date downloads
            date_downloads = self._get_overall_downloads(date)
            self.logger.info(
                f"[{self.name}] Downloads for {date}: {date_downloads}"
            )

            return {
                "pypi_downloads_date": date_downloads,
                "pypi_downloads_last_day": last_day,
                "pypi_downloads_last_week": last_week,
                "pypi_downloads_last_month": last_month,
            }

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                self.logger.error(
                    f"[{self.name}] Package not found: {self.package_name}"
                )
            else:
                self.logger.error(f"[{self.name}] PyPI API error: {e}")
            raise
        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect PyPI data: {e}")
            raise

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform PyPI data to Feishu format."""
        return {
            "Date": date,
            "pypi_downloads": data.get("pypi_downloads_date", 0),
            "pypi_downloads_last_day": data.get("pypi_downloads_last_day", 0),
            "pypi_downloads_last_week": data.get("pypi_downloads_last_week", 0),
            "pypi_downloads_last_month": data.get("pypi_downloads_last_month", 0),
        }
