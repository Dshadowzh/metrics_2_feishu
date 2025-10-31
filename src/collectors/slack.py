"""Slack workspace metrics collector."""
from typing import Dict, Any
from datetime import datetime, timedelta

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from src.collectors.base import BaseCollector
from src.utils.config import Config


class SlackCollector(BaseCollector):
    """Collector for Slack workspace metrics."""

    def __init__(self):
        """Initialize Slack collector."""
        super().__init__("Slack")
        self.token = Config.SLACK_TOKEN
        self.client = None

    def validate_config(self) -> bool:
        """Validate Slack configuration."""
        if not self.token:
            raise ValueError("SLACK_TOKEN is not configured")
        return True

    def _get_client(self) -> WebClient:
        """Get or create Slack client."""
        if self.client is None:
            self.client = WebClient(token=self.token)
        return self.client

    def _get_workspace_member_count(self) -> int:
        """
        Get total workspace member count.

        Returns:
            Number of members in workspace
        """
        client = self._get_client()

        try:
            # Get all users (paginated)
            all_users = []
            cursor = None

            while True:
                response = client.users_list(limit=200, cursor=cursor)
                users = response["members"]

                # Filter out bots and deleted users
                active_users = [
                    u for u in users
                    if not u.get("is_bot", False)
                    and not u.get("deleted", False)
                    and u.get("id") != "USLACKBOT"
                ]
                all_users.extend(active_users)

                cursor = response.get("response_metadata", {}).get("next_cursor")
                if not cursor:
                    break

            return len(all_users)

        except SlackApiError as e:
            self.logger.error(f"[{self.name}] Error getting member count: {e}")
            raise

    def _get_channel_message_counts(self, date: str) -> Dict[str, int]:
        """
        Get message counts for all public channels.

        Note: This uses the conversations API which doesn't provide historical
        daily counts. We'll get the total message count as of the query date.

        Args:
            date: Date string (for logging purposes)

        Returns:
            Dictionary with channel message statistics
        """
        client = self._get_client()

        try:
            # Get all public channels
            all_channels = []
            cursor = None

            while True:
                response = client.conversations_list(
                    types="public_channel",
                    exclude_archived=True,
                    limit=200,
                    cursor=cursor
                )
                all_channels.extend(response["channels"])

                cursor = response.get("response_metadata", {}).get("next_cursor")
                if not cursor:
                    break

            # Count total messages across channels
            total_messages = 0
            channel_count = len(all_channels)

            # Note: Getting exact message counts requires reading message history
            # which requires 'channels:history' scope. If not available, we skip this.

            # Try to count messages if we have the right scope
            has_history_scope = False
            try:
                # Test if we have history scope by trying one channel
                if all_channels:
                    test_response = client.conversations_history(
                        channel=all_channels[0]["id"],
                        limit=1
                    )
                    has_history_scope = True
            except SlackApiError as e:
                if "missing_scope" in str(e):
                    self.logger.info(
                        f"[{self.name}] Message history disabled: missing 'channels:history' scope. "
                        "Add this scope to get message counts."
                    )
                    has_history_scope = False

            if has_history_scope:
                # Count messages in the last 24 hours
                oldest_timestamp = (
                    datetime.strptime(date, "%Y-%m-%d") - timedelta(days=1)
                ).timestamp()

                for channel in all_channels[:10]:  # Limit to first 10 channels to avoid rate limits
                    try:
                        response = client.conversations_history(
                            channel=channel["id"],
                            oldest=str(oldest_timestamp),
                            limit=1000
                        )
                        total_messages += len(response["messages"])
                    except SlackApiError as e:
                        self.logger.warning(
                            f"[{self.name}] Could not get history for {channel['name']}: {e}"
                        )
                        continue

            return {
                "channel_count": channel_count,
                "message_count_sample": total_messages  # Sample from first 10 channels
            }

        except SlackApiError as e:
            self.logger.error(f"[{self.name}] Error getting channel data: {e}")
            raise

    def collect(self, date: str) -> Dict[str, Any]:
        """
        Collect Slack metrics for specified date.

        Args:
            date: Date string in YYYY-MM-DD format

        Returns:
            Dictionary with Slack metrics
        """
        try:
            # Get workspace member count
            member_count = self._get_workspace_member_count()
            self.logger.info(f"[{self.name}] Workspace members: {member_count}")

            # Get channel statistics
            channel_data = self._get_channel_message_counts(date)
            self.logger.info(
                f"[{self.name}] Channels: {channel_data['channel_count']}, "
                f"Messages (sample): {channel_data['message_count_sample']}"
            )

            return {
                "slack_members": member_count,
                "slack_channels": channel_data["channel_count"],
                "slack_messages_sample": channel_data["message_count_sample"]
            }

        except Exception as e:
            self.logger.error(f"[{self.name}] Failed to collect Slack data: {e}")
            raise

    def transform_to_feishu_format(self, date: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Transform Slack data to Feishu format."""
        return {
            "Date": date,
            "slack_members": data.get("slack_members", 0),
            "slack_channels": data.get("slack_channels", 0),
            "slack_messages": data.get("slack_messages_sample", 0),
        }
