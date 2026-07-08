from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db, AsyncSessionLocal
from app.models.models import User, Repository, SecurityReport, RiskLevel
from app.schemas.security import SecurityReportOut, SecuritySummaryOut

router = APIRouter(prefix="/security", tags=["Security Center"])


async def run_scan_background(repo_id: str):
    """Background task runner to execute the repository security scan."""
    async with AsyncSessionLocal() as db:
        try:
            from app.services.security_scan import scan_repository
            await scan_repository(db, repo_id)
        except Exception:
            pass


@router.get("/summary", response_model=SecuritySummaryOut)
async def get_security_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve aggregate security center stats for the user's repositories."""
    base_query = (
        select(SecurityReport)
        .join(Repository, Repository.id == SecurityReport.repository_id)
        .where(Repository.owner_id == user.id)
    )
    
    # Subqueries to compute totals
    total_scanned = await db.scalar(
        select(func.count()).select_from(base_query.subquery())
    )
    
    critical_count = await db.scalar(
        select(func.count()).select_from(
            base_query.where(SecurityReport.risk_level == RiskLevel.CRITICAL).subquery()
        )
    )
    high_count = await db.scalar(
        select(func.count()).select_from(
            base_query.where(SecurityReport.risk_level == RiskLevel.HIGH).subquery()
        )
    )
    medium_count = await db.scalar(
        select(func.count()).select_from(
            base_query.where(SecurityReport.risk_level == RiskLevel.MEDIUM).subquery()
        )
    )
    low_count = await db.scalar(
        select(func.count()).select_from(
            base_query.where(SecurityReport.risk_level == RiskLevel.LOW).subquery()
        )
    )
    
    total_secrets = await db.scalar(
        select(func.coalesce(func.sum(SecurityReport.secrets_found), 0))
        .join(Repository, Repository.id == SecurityReport.repository_id)
        .where(Repository.owner_id == user.id)
    )
    total_vulns = await db.scalar(
        select(func.coalesce(func.sum(SecurityReport.vulnerable_dependencies), 0))
        .join(Repository, Repository.id == SecurityReport.repository_id)
        .where(Repository.owner_id == user.id)
    )
    
    return SecuritySummaryOut(
        total_scanned_repositories=total_scanned or 0,
        critical_risk_repositories=critical_count or 0,
        high_risk_repositories=high_count or 0,
        medium_risk_repositories=medium_count or 0,
        low_risk_repositories=low_count or 0,
        total_secrets_found=total_secrets or 0,
        total_vulnerable_dependencies=total_vulns or 0,
    )


@router.get("/reports", response_model=list[SecurityReportOut])
async def get_security_reports(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List security reports for all of the user's repositories."""
    result = await db.execute(
        select(SecurityReport)
        .join(Repository, Repository.id == SecurityReport.repository_id)
        .where(Repository.owner_id == user.id)
        .order_by(SecurityReport.scanned_at.desc())
    )
    return result.scalars().all()


@router.get("/reports/{repository_id}", response_model=SecurityReportOut)
async def get_security_report_detail(
    repository_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve detailed security scan results for a specific repository."""
    # Verify ownership
    repo = await db.get(Repository, repository_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found.")
        
    result = await db.execute(
        select(SecurityReport).where(SecurityReport.repository_id == repository_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Security report not found for this repository.")
        
    return report


@router.post("/scan/{repository_id}", status_code=202)
async def trigger_security_scan(
    repository_id: str,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually enqueue a background security scan for a repository."""
    repo = await db.get(Repository, repository_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found.")
        
    background_tasks.add_task(run_scan_background, repo.id)
    return {"status": "scan_started", "repository_id": repo.id}
