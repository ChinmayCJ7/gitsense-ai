from datetime import datetime, UTC
import logging
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.ai import get_llm
from app.models.models import User, Repository, Commit, RepositoryScore

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/wrapped", tags=["GitHub Wrapped"])


@router.get("/{year}")
async def get_github_wrapped(
    year: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generate a yearly summary of repository metrics, commit statistics,
    and overall health grades, along with an LLM-generated coder persona.
    """
    # 1. Fetch commits for the user in the target year
    result = await db.execute(
        select(Commit.committed_at, Repository.primary_language)
        .join(Repository, Repository.id == Commit.repository_id)
        .where(Repository.owner_id == user.id)
        .where(Commit.committed_at >= datetime(year, 1, 1))
        .where(Commit.committed_at <= datetime(year, 12, 31, 23, 59, 59))
    )
    rows = result.all()

    total_commits = len(rows)

    if total_commits == 0:
        return {
            "year": year,
            "total_commits": 0,
            "top_month": "N/A",
            "top_day": "N/A",
            "primary_languages": [],
            "overall_health_grade": "N/A",
            "persona": "The Quiet Achiever",
            "summary_message": "You haven't committed any code in this year yet! Keep coding and start syncing your work."
        }

    # Calculate month and day distributions
    months = []
    days = []
    langs = []
    for committed_at, lang in rows:
        months.append(committed_at.strftime("%B"))
        days.append(committed_at.strftime("%A"))
        if lang:
            langs.append(lang)

    month_counter = Counter(months)
    day_counter = Counter(days)
    lang_counter = Counter(langs)

    top_month = month_counter.most_common(1)[0][0] if month_counter else "N/A"
    top_day = day_counter.most_common(1)[0][0] if day_counter else "N/A"
    primary_languages = [l[0] for l in lang_counter.most_common(3)]

    # 2. Fetch average health score to calculate a grade
    avg_score = await db.scalar(
        select(func.avg(RepositoryScore.health_score))
        .join(Repository, Repository.id == RepositoryScore.repository_id)
        .where(Repository.owner_id == user.id)
    )
    score_val = float(avg_score or 0)

    if score_val >= 90:
        grade = "A+"
    elif score_val >= 80:
        grade = "A"
    elif score_val >= 70:
        grade = "B"
    elif score_val >= 55:
        grade = "C"
    elif score_val >= 35:
        grade = "D"
    else:
        grade = "F"

    # 3. Query LLM to write a fun persona and yearly recap
    context = {
        "user": user.username,
        "year": year,
        "total_commits": total_commits,
        "top_month": top_month,
        "top_day_of_week": top_day,
        "languages": list(lang_counter.keys())[:5],
        "grade": grade
    }

    prompt = f"""
Act as a fun, creative Git wrapped narrator. Analyze this developer's coding statistics:
{json_dumps(context)}

Generate:
1. A unique, quirky coder persona (e.g. 'Late Night Code Sorcerer', 'Bug Crusher Supreme', 'Elegant Documenter', 'Weekend Warrior').
2. A fun, personalized 2-sentence summary message wrapping up their year.

Return ONLY a valid JSON object matching this schema. Do not output any markdown code blocks.

JSON Schema:
{{
  "persona": "Persona Title Here",
  "summary_message": "Recap message here."
}}
"""
    # Simple JSON encoder helper in scope
    import json
    
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        # clean markdown codeblocks if any
        s = response.content.strip()
        if s.startswith("```json"):
            s = s[7:]
        elif s.startswith("```"):
            s = s[3:]
        if s.endswith("```"):
            s = s[:-3]
        data = json.loads(s.strip())
    except Exception as e:
        logger.error("Wrapped persona evaluation failed: %s", str(e))
        data = {
            "persona": "Code Architect",
            "summary_message": f"In {year}, you pushed {total_commits} commits, with {top_month} being your peak month. Keep up the clean building!"
        }

    return {
        "year": year,
        "total_commits": total_commits,
        "top_month": top_month,
        "top_day": top_day,
        "primary_languages": primary_languages,
        "overall_health_grade": grade,
        "persona": data.get("persona", "Code Architect"),
        "summary_message": data.get("summary_message", "")
    }


def json_dumps(d):
    import json
    return json.dumps(d)
