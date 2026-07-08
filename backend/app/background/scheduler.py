import asyncio
import logging
from datetime import datetime, UTC, timedelta
from sqlalchemy import select
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.database import AsyncSessionLocal
from app.models.models import UserSettings, SyncHistory, SyncStatus
from app.services.github_sync import sync_user_github_data

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone="UTC")


async def run_sync_for_user_background(user_id: str):
    """Wrapper to run a user sync with a fresh DB session in a background task."""
    logger.info("Starting background auto-sync for user %s", user_id)
    async with AsyncSessionLocal() as db:
        try:
            await sync_user_github_data(db, user_id)

            # Trigger security scans after auto-sync
            from app.models.models import Repository
            result = await db.execute(
                select(Repository.id).where(Repository.owner_id == user_id)
            )
            repo_ids = result.scalars().all()

            from app.api.v1.repositories import run_background_scan_for_repo
            for rid in repo_ids:
                asyncio.create_task(run_background_scan_for_repo(rid))
        except Exception as e:
            logger.error("Background auto-sync failed for user %s: %s", user_id, str(e))


async def check_and_trigger_auto_sync():
    """Periodic job that checks which users need an auto-sync and triggers it."""
    logger.info("Running background scheduler auto-sync check...")
    async with AsyncSessionLocal() as db:
        try:
            # Select settings for users with auto sync enabled
            result = await db.execute(
                select(UserSettings).where(UserSettings.auto_sync_enabled == True)
            )
            settings_list = result.scalars().all()

            for settings in settings_list:
                user_id = settings.user_id
                interval_hours = settings.auto_sync_interval_hours or 24

                # Get latest successful sync history for user
                history_result = await db.execute(
                    select(SyncHistory)
                    .where(
                        SyncHistory.user_id == user_id,
                        SyncHistory.status == SyncStatus.SUCCESS,
                    )
                    .order_by(SyncHistory.finished_at.desc())
                    .limit(1)
                )
                latest_sync = history_result.scalar_one_or_none()

                should_sync = False
                if not latest_sync:
                    should_sync = True
                    logger.info("User %s has no prior successful sync. Triggering auto-sync.", user_id)
                else:
                    elapsed = datetime.now(UTC).replace(tzinfo=None) - latest_sync.finished_at
                    if elapsed >= timedelta(hours=interval_hours):
                        should_sync = True
                        logger.info(
                            "User %s last synced %s hours ago (interval %s). Triggering auto-sync.",
                            user_id,
                            elapsed.total_seconds() / 3600.0,
                            interval_hours,
                        )

                if should_sync:
                    # Run it in an async task so we don't block the scheduler loop
                    asyncio.create_task(run_sync_for_user_background(user_id))

        except Exception as e:
            logger.error("Error in check_and_trigger_auto_sync scheduler job: %s", str(e))


def start_scheduler():
    """Starts the background APScheduler."""
    if not scheduler.running:
        # Check and trigger auto sync every 30 minutes
        scheduler.add_job(
            check_and_trigger_auto_sync,
            "interval",
            minutes=30,
            id="auto_sync_job",
            replace_existing=True,
        )
        scheduler.start()
        logger.info("Background scheduler started successfully.")


def shutdown_scheduler():
    """Shuts down the background APScheduler."""
    if scheduler.running:
        scheduler.shutdown()
        logger.info("Background scheduler shut down successfully.")
