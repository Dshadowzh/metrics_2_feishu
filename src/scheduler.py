"""Scheduler for automated daily metrics syncing."""
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

from src.sync_manager import SyncManager
from src.utils.config import Config
from src.utils.logger import logger


class MetricsScheduler:
    """Scheduler for automated metrics collection and syncing."""

    def __init__(self):
        """Initialize scheduler."""
        self.scheduler = BlockingScheduler()
        self.sync_manager = SyncManager()
        self.hour = Config.SCHEDULER_HOUR
        self.minute = Config.SCHEDULER_MINUTE

    def sync_job(self):
        """Job function to sync all metrics."""
        logger.info("=" * 80)
        logger.info(f"Starting scheduled sync at {datetime.now()}")
        logger.info("=" * 80)

        try:
            # Sync all available sources
            results = self.sync_manager.sync_all_sources()

            # Log summary
            summary = self.sync_manager.get_sync_summary(results)
            logger.info(summary)

            # Log individual results
            for source, success in results.items():
                status = "SUCCESS" if success else "FAILED"
                logger.info(f"  {source}: {status}")

        except Exception as e:
            logger.error(f"Scheduled sync job failed: {e}")

        logger.info("=" * 80)
        logger.info(f"Completed scheduled sync at {datetime.now()}")
        logger.info("=" * 80)

    def start(self):
        """Start the scheduler."""
        # Add daily job
        self.scheduler.add_job(
            self.sync_job,
            CronTrigger(hour=self.hour, minute=self.minute),
            id='daily_metrics_sync',
            name='Daily metrics sync to Feishu',
            replace_existing=True
        )

        logger.info(
            f"Scheduler started. Daily sync will run at {self.hour:02d}:{self.minute:02d}"
        )
        logger.info("Press Ctrl+C to stop")

        # Print next run time
        next_run = self.scheduler.get_jobs()[0].next_run_time
        logger.info(f"Next scheduled run: {next_run}")

        try:
            self.scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            logger.info("Scheduler stopped")

    def run_once_now(self):
        """Run the sync job once immediately (for testing)."""
        logger.info("Running sync job once (testing mode)")
        self.sync_job()


def start_scheduler():
    """Start the metrics scheduler."""
    try:
        # Validate Feishu configuration
        Config.validate()

        scheduler = MetricsScheduler()
        scheduler.start()

    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file and ensure all required variables are set")
    except Exception as e:
        logger.error(f"Failed to start scheduler: {e}")


def run_test_sync():
    """Run a test sync immediately."""
    try:
        # Validate Feishu configuration
        Config.validate()

        scheduler = MetricsScheduler()
        scheduler.run_once_now()

    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file and ensure all required variables are set")
    except Exception as e:
        logger.error(f"Failed to run test sync: {e}")
