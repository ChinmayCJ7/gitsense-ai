import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.ai import get_llm
from app.models.models import (
    User,
    Repository,
    RepositoryAnalytics,
    RepositoryScore,
    SecurityReport,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["AI Chat Assistant"])


class ChatMessageIn(BaseModel):
    message: str


@router.post("/message")
async def send_chat_message(
    payload: ChatMessageIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    RAG Chat Assistant.
    Retrieves the user's repository metrics and security summaries as RAG context,
    passing them to the LLM to provide contextual answers about their codebase.
    """
    # 1. Fetch user's repository metrics
    result = await db.execute(
        select(Repository, RepositoryScore, SecurityReport, RepositoryAnalytics)
        .outerjoin(RepositoryScore, RepositoryScore.repository_id == Repository.id)
        .outerjoin(SecurityReport, SecurityReport.repository_id == Repository.id)
        .outerjoin(RepositoryAnalytics, RepositoryAnalytics.repository_id == Repository.id)
        .where(Repository.owner_id == user.id)
    )
    rows = result.all()

    # 2. Build RAG context
    context_items = []
    
    # Store ID to name mappings for original repo references
    repo_names = {r[0].id: r[0].full_name for r in rows}
    
    for repo, score, security, analytics in rows:
        dup_of = repo_names.get(analytics.duplicate_of_repo_id) if analytics and analytics.duplicate_of_repo_id else None
        dup_str = f"Duplicate of {dup_of}" if dup_of else "Unique"

        context_items.append({
            "name": repo.full_name,
            "description": repo.description or "No description",
            "primary_language": repo.primary_language or "None",
            "health_score": score.health_score if score else "Uncalculated",
            "security_risk": security.risk_level.value if security else "Unscanned",
            "secrets_found": security.secrets_found if security else 0,
            "vulnerable_packages": security.vulnerable_dependencies if security else 0,
            "uniqueness": dup_str,
            "is_empty": analytics.is_empty if analytics else False
        })

    # 3. Query LLM
    from langchain_core.messages import SystemMessage, HumanMessage

    system_prompt = f"""
You are the GitSense AI Assistant, an elite senior engineering consultant.
The user is asking questions about their coding portfolio and repositories.
Here is the complete context of all repositories owned by the user ({user.username}):

Repositories context:
{context_items}

Rules:
- Be highly specific, referencing their actual repository names.
- Provide concrete, actionable advice based on code health scores and security findings.
- Keep answers concise, developer-friendly, and professional.
"""
    llm = get_llm()
    try:
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=payload.message)
        ]
        response = await llm.ainvoke(messages)
        content = response.content.strip()
    except Exception as e:
        logger.error("AI Chat message generation failed: %s", str(e))
        content = f"Error: GitSense AI model was unable to process your request. Detail: {str(e)}"

    return {"response": content}
