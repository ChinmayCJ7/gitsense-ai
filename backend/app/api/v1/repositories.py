from datetime import datetime, UTC
from fastapi import APIRouter, Depends, Query, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.database import get_db, AsyncSessionLocal
from app.models.models import Repository, RepositoryScore, User, SyncHistory, SyncStatus
from app.schemas.repository import RepositoryOut

router = APIRouter(prefix="/repositories", tags=["Repositories"])


@router.get("", response_model=list[RepositoryOut])
async def list_repositories(
    language: str | None = Query(default=None),
    min_health_score: int | None = Query(default=None, ge=0, le=100),
    is_archived: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Repository)
        .options(selectinload(Repository.score))
        .where(Repository.owner_id == user.id)
    )
    if language:
        stmt = stmt.where(Repository.primary_language == language)
    if is_archived is not None:
        stmt = stmt.where(Repository.is_archived == is_archived)

    if min_health_score is not None:
        stmt = stmt.join(Repository.score).where(RepositoryScore.health_score >= min_health_score)

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    repos = result.scalars().all()

    return repos


async def run_background_scan_for_repo(repo_id: str):
    async with AsyncSessionLocal() as db:
        try:
            from app.services.security_scan import scan_repository
            await scan_repository(db, repo_id)
        except Exception:
            pass


async def run_manual_sync_background(user_id: str, sync_log_id: str):
    async with AsyncSessionLocal() as db:
        try:
            from app.services.github_sync import sync_user_github_data
            await sync_user_github_data(db, user_id, sync_log_id)

            # Auto-trigger security scans for all user repositories
            result = await db.execute(
                select(Repository.id).where(Repository.owner_id == user_id)
            )
            repo_ids = result.scalars().all()

            import asyncio
            for rid in repo_ids:
                asyncio.create_task(run_background_scan_for_repo(rid))
        except Exception:
            pass


@router.post("/sync", status_code=202)
async def trigger_sync(
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check if a sync is already running
    existing = await db.scalar(
        select(SyncHistory)
        .where(SyncHistory.user_id == user.id, SyncHistory.status == SyncStatus.RUNNING)
    )
    if existing:
        return {"sync_id": existing.id, "status": "running"}

    # Create running log entry
    sync_log = SyncHistory(
        user_id=user.id,
        status=SyncStatus.RUNNING,
        started_at=datetime.now(UTC).replace(tzinfo=None),
    )
    db.add(sync_log)
    await db.commit()

    # Dispatch to background task runner
    background_tasks.add_task(run_manual_sync_background, user.id, sync_log.id)

    return {"sync_id": sync_log.id, "status": "started"}


@router.get("/sync/status")
async def get_sync_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Retrieve the user's latest sync run
    result = await db.execute(
        select(SyncHistory)
        .where(SyncHistory.user_id == user.id)
        .order_by(SyncHistory.started_at.desc())
        .limit(1)
    )
    latest_sync = result.scalar_one_or_none()
    if not latest_sync:
        return {"status": "none"}
    
    return {
        "sync_id": latest_sync.id,
        "status": latest_sync.status,
        "repos_synced": latest_sync.repos_synced,
        "error_message": latest_sync.error_message,
        "started_at": latest_sync.started_at,
        "finished_at": latest_sync.finished_at,
    }
