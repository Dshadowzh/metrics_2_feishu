#!/usr/bin/env python3
"""Main CLI entry point for metrics sync to Feishu."""
import argparse
import sys
from datetime import datetime, timedelta

from src.sync_manager import SyncManager
from src.scheduler import start_scheduler, run_test_sync
from src.utils.config import Config
from src.utils.logger import logger


def parse_date(date_str: str) -> str:
    """
    Parse and validate date string.

    Args:
        date_str: Date string in YYYY-MM-DD format, or 'yesterday', 'today'

    Returns:
        Validated date string in YYYY-MM-DD format

    Raises:
        ValueError: If date format is invalid
    """
    if date_str == "yesterday":
        return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    elif date_str == "today":
        return datetime.now().strftime("%Y-%m-%d")
    else:
        # Validate date format
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
            return date_str
        except ValueError:
            raise ValueError(f"Invalid date format: {date_str}. Use YYYY-MM-DD, 'yesterday', or 'today'")


def cmd_sync(args):
    """Execute sync command."""
    try:
        # Validate configuration
        Config.validate()

        # Parse date
        date = parse_date(args.date) if args.date else None

        # Initialize sync manager
        sync_manager = SyncManager()

        # Get available collectors
        available = sync_manager.get_available_collectors()
        logger.info(f"Available collectors: {', '.join(available)}")

        # Determine which sources to sync
        if args.sources == ["all"]:
            logger.info("Syncing all available sources")
            results = sync_manager.sync_all_sources(date)
        else:
            # Validate requested sources
            invalid_sources = [s for s in args.sources if s not in available]
            if invalid_sources:
                logger.error(f"Invalid sources: {', '.join(invalid_sources)}")
                logger.info(f"Available sources: {', '.join(available)}")
                sys.exit(1)

            logger.info(f"Syncing selected sources: {', '.join(args.sources)}")
            results = sync_manager.sync_sources(args.sources, date)

        # Print summary
        summary = sync_manager.get_sync_summary(results)
        logger.info("\n" + "=" * 80)
        logger.info(summary)
        logger.info("=" * 80)

        # Exit with error code if any sync failed
        if not all(results.values()):
            sys.exit(1)

    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file and ensure all required variables are set")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Sync failed: {e}")
        sys.exit(1)


def cmd_list(args):
    """List available data sources."""
    try:
        Config.validate()

        sync_manager = SyncManager()
        available = sync_manager.get_available_collectors()

        print("\nAvailable data sources:")
        print("-" * 40)
        for source in available:
            print(f"  - {source}")

        print(f"\nTotal: {len(available)} sources available")

        # Show which sources are missing configuration
        all_sources = list(sync_manager.COLLECTORS.keys())
        unavailable = [s for s in all_sources if s not in available]

        if unavailable:
            print("\nUnavailable sources (missing configuration):")
            print("-" * 40)
            for source in unavailable:
                print(f"  - {source}")

    except Exception as e:
        logger.error(f"Failed to list sources: {e}")
        sys.exit(1)


def cmd_schedule(args):
    """Start scheduler."""
    if args.test:
        logger.info("Running test sync (once, immediately)")
        run_test_sync()
    else:
        logger.info("Starting scheduler for daily sync")
        start_scheduler()


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Sync metrics from various sources to Feishu multi-dimensional table",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Sync all sources for yesterday
  python main.py sync --sources all

  # Sync specific sources
  python main.py sync --sources github pypistats

  # Sync for a specific date
  python main.py sync --sources all --date 2025-01-15

  # List available sources
  python main.py list

  # Start scheduler (runs daily at configured time)
  python main.py schedule

  # Run a test sync immediately
  python main.py schedule --test
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # Sync command
    parser_sync = subparsers.add_parser("sync", help="Sync data from sources to Feishu")
    parser_sync.add_argument(
        "--sources",
        nargs="+",
        required=True,
        metavar="SOURCE",
        help="Data sources to sync (use 'all' for all sources, or specify: "
             "google_analytics, slack, github, pypistats, linkedin)"
    )
    parser_sync.add_argument(
        "--date",
        type=str,
        help="Date to sync (YYYY-MM-DD, 'yesterday', or 'today'). Default: yesterday"
    )
    parser_sync.set_defaults(func=cmd_sync)

    # List command
    parser_list = subparsers.add_parser("list", help="List available data sources")
    parser_list.set_defaults(func=cmd_list)

    # Schedule command
    parser_schedule = subparsers.add_parser("schedule", help="Start scheduler for daily sync")
    parser_schedule.add_argument(
        "--test",
        action="store_true",
        help="Run sync once immediately (for testing)"
    )
    parser_schedule.set_defaults(func=cmd_schedule)

    # Parse arguments
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Execute command
    args.func(args)


if __name__ == "__main__":
    main()
