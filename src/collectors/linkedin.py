"""LinkedIn company follower count collector via web scraping."""
from typing import Dict, Any
import re
import requests
from bs4 import BeautifulSoup

from src.collectors.base import BaseCollector
from src.utils.config import Config


class LinkedInCollector(BaseCollector):
    """Collector for LinkedIn company follower count."""

    def __init__(self):
        """Initialize LinkedIn collector."""
        super().__init__("LinkedIn")
        self.company_url = Config.LINKEDIN_COMPANY_URL

    def validate_config(self) -> bool:
        """Validate LinkedIn configuration."""
        if not self.company_url:
            raise ValueError("LINKEDIN_COMPANY_URL is not configured")
        return True

    def _scrape_follower_count(self) -> int:
        """
        Scrape follower count from LinkedIn company page.

        Returns:
            Number of followers

        Raises:
            Exception: If scraping fails

        Note:
            LinkedIn actively prevents scraping. This is a basic implementation
            that may not work reliably. For production use, consider:
            1. Using LinkedIn's official API (requires organization access)
            2. Manual data entry
            3. Third-party services that track LinkedIn metrics
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
        }

        try:
            response = requests.get(self.company_url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'html.parser')

            # LinkedIn's structure changes frequently, here are several patterns to try
            patterns = [
                # Pattern 1: Look for follower count in meta tags
                r'(\d+(?:,\d+)*)\s*followers?',
                # Pattern 2: Look for formatted numbers
                r'(\d+(?:\.\d+)?[KMB]?)\s*followers?',
            ]

            text_content = soup.get_text()

            for pattern in patterns:
                matches = re.findall(pattern, text_content, re.IGNORECASE)
                if matches:
                    # Parse the first match
                    follower_str = matches[0]

                    # Handle K (thousand), M (million), B (billion) suffixes
                    multiplier = 1
                    if follower_str.endswith('K'):
                        multiplier = 1000
                        follower_str = follower_str[:-1]
                    elif follower_str.endswith('M'):
                        multiplier = 1000000
                        follower_str = follower_str[:-1]
                    elif follower_str.endswith('B'):
                        multiplier = 1000000000
                        follower_str = follower_str[:-1]

                    # Remove commas
                    follower_str = follower_str.replace(',', '')

                    # Convert to int
                    followers = int(float(follower_str) * multiplier)

                    self.logger.info(f"[{self.name}] Found follower count: {followers}")
                    return followers

            # If no pattern matched, log warning and return 0
            self.logger.warning(
                f"[{self.name}] Could not find follower count in page content. "
                "LinkedIn may have changed their page structure or is blocking scraping."
            )
            return 0

        except requests.exceptions.RequestException as e:
            self.logger.error(f"[{self.name}] Failed to fetch LinkedIn page: {e}")
            raise
        except Exception as e:
            self.logger.error(f"[{self.name}] Error parsing LinkedIn page: {e}")
            raise

    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect LinkedIn follower count.

        Note: Since this is web scraping, we get the current count at query time,
        not historical data for the specific date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with LinkedIn metrics
        """
        try:
            followers = self._scrape_follower_count()

            self.logger.info(f"[{self.name}] Follower count: {followers}")

            return {
                "linkedin_followers": followers
            }

        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect LinkedIn data: {e}")
            # For LinkedIn scraping, we'll return 0 on error rather than failing
            # since scraping is unreliable
            self.logger.warning(
                f"[{self.name}] Returning 0 for LinkedIn followers due to error. "
                "Consider manual data entry or using LinkedIn API."
            )
            return {
                "linkedin_followers": 0
            }

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform LinkedIn data to Feishu format."""
        return {
            "Date": date,
            "linkedin_followers": data.get("linkedin_followers", 0),
        }
