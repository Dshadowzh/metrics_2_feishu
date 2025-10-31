"""Feishu API client for authentication and data operations.

Authentication Flow:
    1. Use APP_ID and APP_SECRET (from config) to get access_token via API
    2. Access token expires in ~2 hours and is automatically refreshed
    3. Use access_token to authenticate Bitable API requests

Configuration Required:
    - FEISHU_APP_ID: Application ID (fixed, from Feishu Open Platform)
    - FEISHU_APP_SECRET: Application Secret (fixed, from Feishu Open Platform)
    - FEISHU_BITABLE_APP_TOKEN: Bitable app token (fixed ID from URL)
    - FEISHU_TABLE_ID: Table ID (fixed ID from URL)

Note:
    - access_token is NOT stored in config - it's obtained automatically
    - BITABLE_APP_TOKEN is NOT an access token - it's a fixed resource ID
"""
import time
from typing import Dict, List, Optional, Any
import requests

from src.utils.config import Config
from src.utils.logger import logger


class FeishuClient:
    """Client for interacting with Feishu (Lark) API."""

    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self):
        """Initialize Feishu client."""
        self.app_id = Config.FEISHU_APP_ID
        self.app_secret = Config.FEISHU_APP_SECRET
        # Bitable app_token is the fixed ID, not the access token
        self.bitable_app_token = Config.FEISHU_BITABLE_APP_TOKEN
        self.table_id = Config.FEISHU_TABLE_ID
        # Access token is automatically obtained and cached (expires in ~2 hours)
        self.access_token = None
        self.token_expiry = 0

    def _get_access_token(self) -> str:
        """
        Get app access token for API authentication.
        Token is automatically obtained using APP_ID and APP_SECRET.
        Token expires in ~2 hours and is automatically refreshed.

        Returns:
            App access token string

        Raises:
            Exception: If authentication fails
        """
        # Return cached token if still valid
        if self.access_token and time.time() < self.token_expiry:
            return self.access_token

        # Use tenant_access_token for bitable API
        # Reference: https://open.feishu.cn/document/server-docs/authentication-management/access-token/tenant_access_token_internal
        url = f"{self.BASE_URL}/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }

        response = requests.post(url, json=payload)

        # Log detailed error for debugging
        if response.status_code != 200:
            logger.error(f"Feishu auth error: {response.status_code} - {response.text}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            error_msg = data.get('msg', 'Unknown error')
            logger.error(f"Feishu auth failed: {error_msg}")
            raise Exception(f"Failed to get access token: {error_msg}")

        self.access_token = data["tenant_access_token"]
        # Token expires in 2 hours, refresh 5 minutes before expiry
        self.token_expiry = time.time() + data.get("expire", 7200) - 300

        logger.info("Successfully obtained Feishu access token (auto-expires in ~2 hours)")
        return self.access_token

    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests with authentication."""
        return {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json"
        }

    def list_records(
        self,
        filter_formula: Optional[str] = None,
        page_size: int = 100
    ) -> List[Dict[str, Any]]:
        """
        List records from the Feishu bitable.

        Args:
            filter_formula: Optional filter formula (e.g., 'CurrentValue.[Date]="2025-01-01"')
            page_size: Number of records per page

        Returns:
            List of record dictionaries
        """
        url = f"{self.BASE_URL}/bitable/v1/apps/{self.bitable_app_token}/tables/{self.table_id}/records"

        params = {"page_size": page_size}
        if filter_formula:
            params["filter"] = filter_formula

        all_records = []
        page_token = None

        while True:
            if page_token:
                params["page_token"] = page_token

            response = requests.get(url, headers=self._get_headers(), params=params)

            # Log detailed error for debugging
            if response.status_code != 200:
                logger.error(f"Feishu API error: {response.status_code} - {response.text}")

            response.raise_for_status()

            data = response.json()
            if data.get("code") != 0:
                error_msg = data.get('msg', 'Unknown error')
                error_code = data.get('code')
                logger.error(f"Feishu API error code {error_code}: {error_msg}")
                raise Exception(f"Failed to list records: {error_msg} (code: {error_code})")

            records = data.get("data", {}).get("items", [])
            all_records.extend(records)

            page_token = data.get("data", {}).get("page_token")
            if not data.get("data", {}).get("has_more", False):
                break

        return all_records

    def get_record_by_date(self, date: str) -> Optional[Dict[str, Any]]:
        """
        Get a record by date field.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Record dictionary if found, None otherwise
        """
        # Fetch all records and filter client-side
        # Feishu's filter formula can be tricky, this is more reliable
        try:
            all_records = self.list_records()

            # Search for matching date in client-side
            for record in all_records:
                fields = record.get("fields", {})
                record_date = fields.get("Date")

                # Handle different date formats
                if record_date == date or str(record_date).startswith(date):
                    return record

            return None
        except Exception as e:
            logger.warning(f"Error searching for record by date: {e}")
            return None

    def create_record(self, fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new record in the Feishu bitable.

        Args:
            fields: Dictionary of field names and values

        Returns:
            Created record data
        """
        url = f"{self.BASE_URL}/bitable/v1/apps/{self.bitable_app_token}/tables/{self.table_id}/records"

        payload = {"fields": fields}

        response = requests.post(url, headers=self._get_headers(), json=payload)

        # Log detailed error for debugging
        if response.status_code != 200:
            logger.error(f"Feishu create record error: {response.status_code}")
            logger.error(f"Response: {response.text}")
            logger.error(f"Payload sent: {payload}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            error_msg = data.get('msg', 'Unknown error')
            error_code = data.get('code')
            logger.error(f"Feishu API error code {error_code}: {error_msg}")
            raise Exception(f"Failed to create record: {error_msg} (code: {error_code})")

        logger.info(f"Created record with date: {fields.get('Date')}")
        return data.get("data", {}).get("record", {})

    def update_record(self, record_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update an existing record in the Feishu bitable.

        Args:
            record_id: ID of the record to update
            fields: Dictionary of field names and values to update

        Returns:
            Updated record data
        """
        url = f"{self.BASE_URL}/bitable/v1/apps/{self.bitable_app_token}/tables/{self.table_id}/records/{record_id}"

        payload = {"fields": fields}

        response = requests.put(url, headers=self._get_headers(), json=payload)
        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            raise Exception(f"Failed to update record: {data.get('msg')}")

        logger.info(f"Updated record {record_id} with date: {fields.get('Date')}")
        return data.get("data", {}).get("record", {})

    def upsert_record(self, date: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        """
        Insert or update a record based on date.

        Args:
            date: Date string in YYYY-MM-DD format
            fields: Dictionary of field names and values (should include 'Date' field)

        Returns:
            Created or updated record data
        """
        # Ensure Date field is included
        fields["Date"] = date

        # Check if record exists
        existing_record = self.get_record_by_date(date)

        if existing_record:
            # Update existing record
            record_id = existing_record["record_id"]
            return self.update_record(record_id, fields)
        else:
            # Create new record
            return self.create_record(fields)

    def batch_upsert_records(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Batch insert or update records.

        Args:
            records: List of record dictionaries with 'date' and field values

        Returns:
            List of created/updated record data
        """
        results = []

        for record in records:
            date = record.get("date")
            if not date:
                logger.warning(f"Skipping record without date: {record}")
                continue

            try:
                result = self.upsert_record(date, record)
                results.append(result)
            except Exception as e:
                logger.error(f"Failed to upsert record for date {date}: {e}")

        return results
