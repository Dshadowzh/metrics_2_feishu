"""Configuration management using environment variables."""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
# Use override=True to ensure .env values take precedence over shell env vars
load_dotenv(override=True)


class Config:
    """Configuration class for managing environment variables."""

    # Feishu Configuration
    FEISHU_APP_ID = os.getenv("FEISHU_APP_ID")
    FEISHU_APP_SECRET = os.getenv("FEISHU_APP_SECRET")
    # Spreadsheet token from URL: https://xxx.feishu.cn/wiki/{spreadsheet_token} or /sheets/{spreadsheet_token}
    FEISHU_SPREADSHEET_TOKEN = os.getenv("FEISHU_SPREADSHEET_TOKEN")
    # Sheet ID is optional - will auto-detect first sheet if not provided
    FEISHU_SHEET_ID = os.getenv("FEISHU_SHEET_ID")
    # Bitable (multi-dimensional table) configuration
    FEISHU_BITABLE_APP_TOKEN = os.getenv("FEISHU_BITABLE_APP_TOKEN")
    FEISHU_TABLE_ID = os.getenv("FEISHU_TABLE_ID")

    # Google Analytics Configuration
    GA_PROPERTY_ID = os.getenv("GA_PROPERTY_ID")
    GOOGLE_APPLICATION_CREDENTIALS = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    GA_SITE_DOCS = os.getenv("GA_SITE_DOCS", "docs.datus.ai")
    GA_SITE_MAIN = os.getenv("GA_SITE_MAIN", "datus.ai")

    # Slack Configuration
    SLACK_TOKEN = os.getenv("SLACK_TOKEN")

    # GitHub Configuration
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
    GITHUB_REPO_OWNER = os.getenv("GITHUB_REPO_OWNER", "Datus-ai")
    GITHUB_REPO_NAME = os.getenv("GITHUB_REPO_NAME", "Datus-agent")

    # LinkedIn Configuration
    LINKEDIN_COMPANY_URL = os.getenv("LINKEDIN_COMPANY_URL", "https://www.linkedin.com/company/datusai/")

    # PyPI Configuration
    PYPI_PACKAGE_NAME = os.getenv("PYPI_PACKAGE_NAME", "datus-agent")

    # Scheduler Configuration
    SCHEDULER_ENABLED = os.getenv("SCHEDULER_ENABLED", "true").lower() == "true"
    SCHEDULER_HOUR = int(os.getenv("SCHEDULER_HOUR", "0"))
    SCHEDULER_MINUTE = int(os.getenv("SCHEDULER_MINUTE", "0"))

    @classmethod
    def validate(cls):
        """Validate that required environment variables are set."""
        required_vars = {
            "FEISHU_APP_ID": cls.FEISHU_APP_ID,
            "FEISHU_APP_SECRET": cls.FEISHU_APP_SECRET,
            "FEISHU_SPREADSHEET_TOKEN": cls.FEISHU_SPREADSHEET_TOKEN,
        }

        missing = [var for var, value in required_vars.items() if not value]

        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")

        return True

    @classmethod
    def get_enabled_sources(cls):
        """Return list of data sources that have valid configuration."""
        sources = []

        if cls.GA_PROPERTY_ID and cls.GOOGLE_APPLICATION_CREDENTIALS:
            sources.append("google_analytics")

        if cls.SLACK_TOKEN:
            sources.append("slack")

        sources.append("github")  # GitHub API works without token (lower rate limit)
        sources.append("pypistats")  # PyPI Stats doesn't require auth
        sources.append("linkedin")  # Web scraping doesn't require auth

        return sources
