"""Google Analytics data collector."""
import os
import json
from typing import Dict, Any

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Metric,
    RunReportRequest,
    FilterExpression,
    Filter,
)
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account

from src.collectors.base import BaseCollector
from src.utils.config import Config


class GoogleAnalyticsCollector(BaseCollector):
    """Collector for Google Analytics pageview data."""

    def __init__(self):
        """Initialize Google Analytics collector."""
        super().__init__("GoogleAnalytics")
        self.property_id = Config.GA_PROPERTY_ID
        self.credentials_path = Config.GOOGLE_APPLICATION_CREDENTIALS
        self.site_docs = Config.GA_SITE_DOCS
        self.site_main = Config.GA_SITE_MAIN
        self.client = None

    def validate_config(self) -> bool:
        """Validate Google Analytics configuration."""
        if not self.property_id:
            raise ValueError("GA_PROPERTY_ID is not configured")
        if not self.credentials_path:
            raise ValueError("GOOGLE_APPLICATION_CREDENTIALS is not configured")
        if not os.path.exists(self.credentials_path):
            raise ValueError(f"Credentials file not found: {self.credentials_path}")
        return True

    def _load_credentials(self):
        """Load credentials from file, supporting both service account and OAuth2."""
        if not os.path.exists(self.credentials_path):
            raise ValueError(f"Credentials file not found: {self.credentials_path}")

        with open(self.credentials_path, 'r') as f:
            creds_data = json.load(f)

        # Check credential type
        cred_type = creds_data.get('type')

        if cred_type == 'service_account':
            # Service account credentials
            return service_account.Credentials.from_service_account_file(
                self.credentials_path,
                scopes=['https://www.googleapis.com/auth/analytics.readonly']
            )
        elif cred_type == 'authorized_user':
            # OAuth2 authorized user credentials
            return Credentials.from_authorized_user_file(
                self.credentials_path,
                scopes=['https://www.googleapis.com/auth/analytics.readonly']
            )
        else:
            raise ValueError(
                f"Invalid credentials type: {cred_type}. "
                f"Expected 'service_account' or 'authorized_user'. "
                f"Please run 'python setup_ga_auth.py' to set up OAuth2 authentication."
            )

    def _get_client(self) -> BetaAnalyticsDataClient:
        """Get or create GA client with proper credentials."""
        if self.client is None:
            credentials = self._load_credentials()
            self.client = BetaAnalyticsDataClient(credentials=credentials)
        return self.client

    def _get_pageviews_for_hostname(self, hostname: str, date: str) -> int:
        """
        Get pageviews for a specific hostname and date.

        Args:
            hostname: Hostname to filter (e.g., 'docs.datus.ai')
            date: Date string in YYYY-MM-DD format

        Returns:
            Number of pageviews
        """
        client = self._get_client()

        # Create dimension filter for hostname
        dimension_filter = FilterExpression(
            filter=Filter(
                field_name="hostName",
                string_filter=Filter.StringFilter(
                    match_type=Filter.StringFilter.MatchType.EXACT,
                    value=hostname
                )
            )
        )

        request = RunReportRequest(
            property=f"properties/{self.property_id}",
            dimensions=[Dimension(name="date")],
            metrics=[Metric(name="screenPageViews")],
            date_ranges=[DateRange(start_date=date, end_date=date)],
            dimension_filter=dimension_filter,
        )

        response = client.run_report(request)

        # Sum up all pageviews (should be one row for the date)
        total_views = 0
        for row in response.rows:
            total_views += int(row.metric_values[0].value)

        return total_views

    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect Google Analytics data for specified date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with pageview metrics
        """
        try:
            # Get pageviews for docs.datus.ai
            docs_views = self._get_pageviews_for_hostname(self.site_docs, date)
            self.logger.info(f"[{self.name}] {self.site_docs} pageviews: {docs_views}")

            # Get pageviews for datus.ai
            main_views = self._get_pageviews_for_hostname(self.site_main, date)
            self.logger.info(f"[{self.name}] {self.site_main} pageviews: {main_views}")

            return {
                "docs_datus_ai_views": docs_views,
                "datus_ai_views": main_views,
                "total_views": docs_views + main_views
            }

        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect GA data: {e}")
            raise

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform GA data to Feishu format."""
        return {
            "Date": date,
            "docs.datus.ai_views": data.get("docs_datus_ai_views", 0),
            "datus.ai_views": data.get("datus_ai_views", 0),
            "total_ga_views": data.get("total_views", 0),
        }
