"""GitHub repository metrics collector."""
from typing import Dict, Any
import requests

from src.collectors.base import BaseCollector
from src.utils.config import Config


class GitHubCollector(BaseCollector):
    """Collector for GitHub repository metrics."""

    API_BASE = "https://api.github.com"

    def __init__(self):
        """Initialize GitHub collector."""
        super().__init__("GitHub")
        self.token = Config.GITHUB_TOKEN
        self.repo_owner = Config.GITHUB_REPO_OWNER
        self.repo_name = Config.GITHUB_REPO_NAME

    def validate_config(self) -> bool:
        """Validate GitHub configuration."""
        if not self.repo_owner:
            raise ValueError("GITHUB_REPO_OWNER is not configured")
        if not self.repo_name:
            raise ValueError("GITHUB_REPO_NAME is not configured")
        return True

    def _get_headers(self) -> Dict[str, str]:
        """Get headers for GitHub API requests."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "MetricsSync/1.0"
        }

        if self.token:
            headers["Authorization"] = f"token {self.token}"

        return headers

    def _get_repo_data(self) -> Dict[str, Any]:
        """
        Get repository data from GitHub API.

        Returns:
            Repository data dictionary

        Raises:
            Exception: If API request fails
        """
        url = f"{self.API_BASE}/repos/{self.repo_owner}/{self.repo_name}"

        response = requests.get(url, headers=self._get_headers())
        response.raise_for_status()

        return response.json()

    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect GitHub repository metrics.

        Note: GitHub doesn't provide historical star counts via API,
        so we get the current star count for the given date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with GitHub metrics
        """
        try:
            repo_data = self._get_repo_data()

            stars = repo_data.get("stargazers_count", 0)
            forks = repo_data.get("forks_count", 0)
            watchers = repo_data.get("watchers_count", 0)
            open_issues = repo_data.get("open_issues_count", 0)

            self.logger.info(
                f"[{self.name}] {self.repo_owner}/{self.repo_name} - "
                f"Stars: {stars}, Forks: {forks}, Watchers: {watchers}"
            )

            return {
                "github_stars": stars,
                "github_forks": forks,
                "github_watchers": watchers,
                "github_open_issues": open_issues,
            }

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                self.logger.error(
                    f"[{self.name}] Repository not found: {self.repo_owner}/{self.repo_name}. "
                    "Check the repository name or ensure it's public."
                )
            elif e.response.status_code == 401:
                self.logger.error(
                    f"[{self.name}] Unauthorized: {self.repo_owner}/{self.repo_name} is a private repository. "
                    "Add GITHUB_TOKEN to your .env file with access to this repository."
                )
            elif e.response.status_code == 403:
                self.logger.error(
                    f"[{self.name}] Rate limit exceeded or access forbidden. "
                    "Add GITHUB_TOKEN for higher rate limits (5000/hour vs 60/hour)."
                )
            else:
                self.logger.error(f"[{self.name}] GitHub API error: {e}")
            raise
        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect GitHub data: {e}")
            raise

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform GitHub data to Feishu format."""
        return {
            "Date": date,
            "github_stars": data.get("github_stars", 0),
            "github_forks": data.get("github_forks", 0),
            "github_watchers": data.get("github_watchers", 0),
            "github_issues": data.get("github_open_issues", 0),
        }
