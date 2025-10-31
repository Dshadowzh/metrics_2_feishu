"""Feishu Sheets API client for writing data to spreadsheets."""
import time
from typing import Dict, List, Any, Optional
import requests
from datetime import datetime

from src.utils.config import Config
from src.utils.logger import logger


class FeishuSheetsClient:
    """Client for interacting with Feishu Sheets API."""

    BASE_URL = "https://open.feishu.cn/open-apis"

    def __init__(self, spreadsheet_token: str, sheet_id: str = None):
        """
        Initialize Feishu Sheets client.

        Args:
            spreadsheet_token: Spreadsheet token (from URL: /sheets/{token})
            sheet_id: Optional sheet ID. If not provided, will auto-detect first sheet.
        """
        self.app_id = Config.FEISHU_APP_ID
        self.app_secret = Config.FEISHU_APP_SECRET
        self.spreadsheet_token = spreadsheet_token
        self._sheet_id = sheet_id
        self._sheet_id_cached = False
        self.access_token = None
        self.token_expiry = 0

    @property
    def sheet_id(self) -> str:
        """
        Get sheet_id, auto-detecting from API if not provided.

        Returns:
            str: The sheet ID
        """
        if self._sheet_id is None and not self._sheet_id_cached:
            # Auto-detect sheet_id from first sheet
            logger.info("sheet_id not provided, auto-detecting from spreadsheet...")
            try:
                info = self.get_sheet_info()

                # Debug: log the structure
                logger.debug(f"API response keys: {list(info.keys())}")

                # Try different possible response structures
                sheets_list = None
                if 'sheets' in info:
                    sheets_list = info['sheets']
                elif 'spreadsheet' in info and 'sheets' in info['spreadsheet']:
                    sheets_list = info['spreadsheet']['sheets']

                if sheets_list and len(sheets_list) > 0:
                    self._sheet_id = sheets_list[0].get('sheetId')
                    sheet_title = sheets_list[0].get('title', 'Unknown')
                    logger.info(f"✅ Auto-detected sheet_id: {self._sheet_id} (title: {sheet_title})")
                else:
                    # Log full response for debugging
                    import json
                    logger.error(f"API response: {json.dumps(info, indent=2)}")
                    raise ValueError("No sheets found in spreadsheet")
                self._sheet_id_cached = True
            except Exception as e:
                logger.error(f"Failed to auto-detect sheet_id: {e}")
                raise ValueError(f"Could not auto-detect sheet_id: {e}")

        if self._sheet_id is None:
            raise ValueError("sheet_id is required but not provided and could not be auto-detected")

        return self._sheet_id

    def _get_access_token(self) -> str:
        """
        Get app access token for API authentication.
        Token is automatically obtained using APP_ID and APP_SECRET.

        Returns:
            App access token string

        Raises:
            Exception: If authentication fails
        """
        # Return cached token if still valid
        if self.access_token and time.time() < self.token_expiry:
            return self.access_token

        url = f"{self.BASE_URL}/auth/v3/tenant_access_token/internal"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }

        response = requests.post(url, json=payload)

        if response.status_code != 200:
            logger.error(f"Feishu auth error: {response.status_code} - {response.text}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            error_msg = data.get('msg', 'Unknown error')
            logger.error(f"Feishu auth failed: {error_msg}")
            raise Exception(f"Failed to get access token: {error_msg}")

        self.access_token = data["tenant_access_token"]
        self.token_expiry = time.time() + data.get("expire", 7200) - 300

        logger.info("Successfully obtained Feishu access token (auto-expires in ~2 hours)")
        return self.access_token

    def _get_headers(self) -> Dict[str, str]:
        """Get headers for API requests with authentication."""
        return {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json"
        }

    def get_sheet_info(self) -> Dict[str, Any]:
        """
        Get spreadsheet metadata including sheets list.

        Returns:
            Spreadsheet information with sheets array
        """
        # Use v2 metainfo API which returns sheets list
        url = f"{self.BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/metainfo"

        response = requests.get(url, headers=self._get_headers())

        if response.status_code != 200:
            logger.error(f"Failed to get sheet info: {response.status_code} - {response.text}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            raise Exception(f"Failed to get sheet info: {data.get('msg')}")

        return data.get("data", {})

    def read_range(self, range_spec: str) -> List[List[Any]]:
        """
        Read data from a specified range.

        Args:
            range_spec: Range specification (e.g., "Sheet1!A1:D10")

        Returns:
            List of rows, each row is a list of cell values
        """
        url = f"{self.BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values/{range_spec}"

        response = requests.get(url, headers=self._get_headers())

        if response.status_code != 200:
            logger.error(f"Failed to read range: {response.status_code} - {response.text}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            raise Exception(f"Failed to read range: {data.get('msg')}")

        # API returns values in data.valueRange.values
        return data.get("data", {}).get("valueRange", {}).get("values", [])

    def write_range(
        self,
        range_spec: str,
        values: List[List[Any]],
        value_render_option: str = "ToString"
    ) -> Dict[str, Any]:
        """
        Write data to a specified range.

        Args:
            range_spec: Range specification (e.g., "Sheet1!A1:D10")
            values: 2D list of values to write (rows x columns)
            value_render_option: How to interpret values ("ToString" or "Formula")

        Returns:
            Response data from API

        Example:
            values = [
                ["Date", "Views", "Stars"],
                ["2025-01-01", 100, 50],
                ["2025-01-02", 120, 55]
            ]
            client.write_range("Sheet1!A1:C3", values)
        """
        url = f"{self.BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values"

        payload = {
            "valueRange": {
                "range": range_spec,
                "values": values
            }
        }

        # Add value render option as query parameter
        params = {"valueRenderOption": value_render_option}

        response = requests.put(url, headers=self._get_headers(), json=payload, params=params)

        if response.status_code != 200:
            logger.error(f"Failed to write range: {response.status_code}")
            logger.error(f"Response: {response.text}")
            logger.error(f"Payload: {payload}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            error_msg = data.get('msg', 'Unknown error')
            error_code = data.get('code')
            logger.error(f"Feishu API error code {error_code}: {error_msg}")
            raise Exception(f"Failed to write range: {error_msg} (code: {error_code})")

        logger.info(f"Successfully wrote data to range: {range_spec}")
        return data.get("data", {})

    def append_rows(
        self,
        sheet_id: str,
        values: List[List[Any]]
    ) -> Dict[str, Any]:
        """
        Append rows to the end of a sheet.

        Args:
            sheet_id: Sheet ID (not spreadsheet token)
            values: Rows to append

        Returns:
            Response data
        """
        url = f"{self.BASE_URL}/sheets/v2/spreadsheets/{self.spreadsheet_token}/values_append"

        payload = {
            "valueRange": {
                "range": f"{sheet_id}!A:Z",  # Column range (A to Z covers most use cases)
                "values": values
            }
        }

        params = {
            "insertDataOption": "INSERT_ROWS",
            "valueRenderOption": "ToString"
        }

        response = requests.post(url, headers=self._get_headers(), json=payload, params=params)

        if response.status_code != 200:
            logger.error(f"Failed to append rows: {response.status_code} - {response.text}")

        response.raise_for_status()

        data = response.json()
        if data.get("code") != 0:
            raise Exception(f"Failed to append rows: {data.get('msg')}")

        logger.info(f"Successfully appended {len(values)} rows")
        return data.get("data", {})

    def find_row_by_date(self, date: str, date_column: str = "A") -> Optional[int]:
        """
        Find row number containing a specific date.

        Args:
            date: Date string to search for
            date_column: Column containing dates (default "A")

        Returns:
            Row number (1-indexed) if found, None otherwise
        """
        # Read first 1000 rows from date column
        # Include sheet_id in range specification
        range_spec = f"{self.sheet_id}!{date_column}:{date_column}"

        try:
            values = self.read_range(range_spec)

            for i, row in enumerate(values, start=1):
                if row and str(row[0]) == date:
                    return i

            return None

        except Exception as e:
            logger.warning(f"Error searching for date: {e}")
            return None

    def upsert_metrics_row(
        self,
        date: str,
        metrics: Dict[str, Any],
        date_column: str = "A"
    ) -> bool:
        """
        Insert or update a metrics row by date.

        Args:
            date: Date string (YYYY-MM-DD)
            metrics: Dictionary of metric name -> value
            date_column: Column containing dates

        Returns:
            True if successful
        """
        # Find existing row
        row_num = self.find_row_by_date(date, date_column)

        # Prepare row data (Date + metrics values)
        row_values = [date] + list(metrics.values())

        if row_num:
            # Update existing row
            # Include sheet_id in range specification
            range_spec = f"{self.sheet_id}!{date_column}{row_num}:Z{row_num}"
            self.write_range(range_spec, [row_values])
            logger.info(f"Updated row {row_num} for date {date}")
        else:
            # Append new row (append_rows needs sheet_id as separate parameter)
            self.append_rows(self.sheet_id, [row_values])
            logger.info(f"Appended new row for date {date}")

        return True
