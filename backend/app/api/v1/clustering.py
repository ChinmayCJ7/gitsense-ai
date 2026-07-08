from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.database import get_db, AsyncSessionLocal
from app.models.models import User, Repository, RepositoryAnalytics

router = APIRouter(prefix="/repositories/clustering", tags=["Clustering & Duplicate Detection"])


async def run_clustering_background(user_id: str):
    """Background task runner to execute the repository embeddings generation + clustering."""
    async with AsyncSessionLocal() as db:
        try:
            from app.services.clustering import cluster_and_detect_duplicates
            await cluster_and_detect_duplicates(db, user_id)
        except Exception:
            pass


@router.post("/run", status_code=202)
async def trigger_clustering(
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Enqueue background clustering and duplicate detection for the user's repositories."""
    count = await db.scalar(
        select(func.count(Repository.id)).where(Repository.owner_id == user.id)
    )
    if not count or count == 0:
        raise HTTPException(
            status_code=400,
            detail="You have no repositories to cluster. Please sync your GitHub account first.",
        )

    background_tasks.add_task(run_clustering_background, user.id)
    return {"status": "clustering_started", "user_id": user.id}


@router.get("/results")
async def get_clustering_results(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the latest clustering categories and duplicate repository warnings."""
    # Fetch all repos and analytics
    result = await db.execute(
        select(Repository, RepositoryAnalytics)
        .join(RepositoryAnalytics, RepositoryAnalytics.repository_id == Repository.id)
        .where(Repository.owner_id == user.id)
    )
    pairs = result.all()

    if not pairs:
        return {"clusters": [], "duplicates": []}

    # Group by cluster label
    clusters_map = {}
    duplicates = []
    
    # Store repo ID to name map for original repo lookup
    repo_names = {p[0].id: p[0].full_name for p in pairs}

    for repo, analytics in pairs:
        # Check if marked as duplicate
        if analytics.duplicate_of_repo_id:
            orig_name = repo_names.get(analytics.duplicate_of_repo_id, "Unknown Repository")
            duplicates.append({
                "duplicate_repo_id": repo.id,
                "duplicate_repo_name": repo.full_name,
                "original_repo_id": analytics.duplicate_of_repo_id,
                "original_repo_name": orig_name,
                "similarity": analytics.duplicate_similarity,
            })

        # Add to clusters
        label = analytics.cluster_label or "Uncategorized"
        if label not in clusters_map:
            clusters_map[label] = []

        clusters_map[label].append({
            "id": repo.id,
            "name": repo.name,
            "full_name": repo.full_name,
            "description": repo.description,
            "primary_language": repo.primary_language,
            "is_private": repo.is_private,
            "is_archived": repo.is_archived,
        })

    # Format output lists
    clusters_out = []
    for label, repos_list in clusters_map.items():
        clusters_out.append({
            "label": label,
            "repositories": repos_list
        })

    return {
        "clusters": clusters_out,
        "duplicates": duplicates
    }
