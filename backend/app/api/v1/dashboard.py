from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.models import Language, Repository, RepositoryAnalytics, RepositoryLanguage, User
from app.schemas.repository import DashboardSummaryOut

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
async def get_dashboard_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    base = select(Repository).where(Repository.owner_id == user.id)

    total = await db.scalar(select(func.count()).select_from(base.subquery()))

    private_count = await db.scalar(
        select(func.count()).select_from(
            base.where(Repository.is_private.is_(True)).subquery()
        )
    )
    archived_count = await db.scalar(
        select(func.count()).select_from(
            base.where(Repository.is_archived.is_(True)).subquery()
        )
    )
    forked_count = await db.scalar(
        select(func.count()).select_from(base.where(Repository.is_fork.is_(True)).subquery())
    )
    empty_count = await db.scalar(
        select(func.count())
        .select_from(
            base.join(Repository.analytics).where(RepositoryAnalytics.is_empty.is_(True)).subquery()
        )
    )
    stars_sum = await db.scalar(select(func.coalesce(func.sum(Repository.stars), 0)).where(
        Repository.owner_id == user.id
    ))
    forks_sum = await db.scalar(select(func.coalesce(func.sum(Repository.forks), 0)).where(
        Repository.owner_id == user.id
    ))
    issues_sum = await db.scalar(select(func.coalesce(func.sum(Repository.open_issues), 0)).where(
        Repository.owner_id == user.id
    ))

    lang_rows = await db.execute(
        select(Language.name, func.sum(RepositoryLanguage.bytes_count).label("bytes"))
        .join(RepositoryLanguage, RepositoryLanguage.language_id == Language.id)
        .join(Repository, Repository.id == RepositoryLanguage.repository_id)
        .where(Repository.owner_id == user.id)
        .group_by(Language.name)
        .order_by(func.sum(RepositoryLanguage.bytes_count).desc())
        .limit(8)
    )
    top_languages = [{"language": name, "bytes": int(b)} for name, b in lang_rows.all()]

    return DashboardSummaryOut(
        total_repositories=total or 0,
        public_repositories=(total or 0) - (private_count or 0),
        private_repositories=private_count or 0,
        archived_repositories=archived_count or 0,
        empty_repositories=empty_count or 0,
        forked_repositories=forked_count or 0,
        total_stars=stars_sum or 0,
        total_forks=forks_sum or 0,
        total_open_issues=issues_sum or 0,
        top_languages=top_languages,
    )
