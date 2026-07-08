import json
import logging
from io import BytesIO
from datetime import datetime, UTC
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from fpdf import FPDF

from app.api.deps import get_current_user
from app.core.database import get_db, AsyncSessionLocal
from app.core.ai import get_llm
from app.models.models import (
    User,
    Repository,
    RepositoryAnalytics,
    RepositoryScore,
    SecurityReport,
    AIReport,
    GithubAccount,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai-reports", tags=["AI Reports (Doctor & Portfolio)"])


def clean_json_markdown(llm_output: str) -> str:
    """Cleans up markdown code blocks if the LLM wrapped JSON in them."""
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()


@router.post("/doctor/{repository_id}")
async def evaluate_repository_doctor(
    repository_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Run an AI diagnostic report on a specific repository (Repository Doctor).
    Uses the configured LLM to generate analysis and roadmap, saving to database.
    """
    # 1. Fetch Repository and ensure ownership
    repo = await db.get(Repository, repository_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found.")

    # 2. Gather context
    analytics_select = await db.execute(
        select(RepositoryAnalytics).where(RepositoryAnalytics.repository_id == repo.id)
    )
    analytics = analytics_select.scalar_one_or_none()

    score_select = await db.execute(
        select(RepositoryScore).where(RepositoryScore.repository_id == repo.id)
    )
    score = score_select.scalar_one_or_none()

    security_select = await db.execute(
        select(SecurityReport).where(SecurityReport.repository_id == repo.id)
    )
    security = security_select.scalar_one_or_none()

    # Build detailed context description
    sec_risk = security.risk_level.value if security else "unscanned"
    sec_secrets = security.secrets_found if security else 0
    sec_vulns = security.vulnerable_dependencies if security else 0
    health_score = score.health_score if score else "N/A"

    context = {
        "name": repo.name,
        "full_name": repo.full_name,
        "description": repo.description or "",
        "primary_language": repo.primary_language or "None",
        "topics": repo.topics or [],
        "stars": repo.stars,
        "forks": repo.forks,
        "size_kb": repo.size_kb,
        "file_count": repo.file_count,
        "commit_count": repo.commit_count,
        "health_score": health_score,
        "security_risk": sec_risk,
        "secrets_found": sec_secrets,
        "vulnerable_dependencies": sec_vulns,
        "has_readme": repo.has_readme,
        "has_docker": repo.has_docker,
        "has_ci": repo.has_ci,
        "has_tests": repo.has_tests,
    }

    # 3. Query LLM
    prompt = f"""
Analyze this GitHub repository metadata and diagnostics data:
{json.dumps(context, indent=2)}

You are an expert Senior Software Engineer and DevOps Architect. Perform a codebase review.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers other than plain JSON.

JSON Schema:
{{
  "purpose": "A concise summary of what this repository/project does based on name, description, and files",
  "strengths_json": ["Strength 1 (e.g. good docker configuration, high commit activity)", "Strength 2"],
  "weaknesses_json": ["Weakness 1 (e.g. lack of tests, security warnings, missing README)", "Weakness 2"],
  "missing_json": ["List of missing files or best practices (e.g. LICENSE, CI/CD pipeline)"],
  "architecture_review": "Assessment of project layout, dependencies, technologies, and structured design",
  "suggested_roadmap_json": ["Roadmap item 1 (next concrete coding steps)", "Roadmap item 2"],
  "maturity_level": "One word: 'Prototype', 'Experimental', 'Developing', or 'Mature'",
  "resume_value_score": 85
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        content_cleaned = clean_json_markdown(response.content)
        data = json.loads(content_cleaned)
    except Exception as e:
        logger.error("LLM evaluation failed or returned invalid JSON: %s", str(e))
        # Fallback template
        data = {
            "purpose": f"A repository named {repo.name} primarily written in {repo.primary_language or 'code'}.",
            "strengths_json": ["Written in popular language " + (repo.primary_language or "code")],
            "weaknesses_json": ["Needs deeper evaluation"],
            "missing_json": ["Needs documentation audit"],
            "architecture_review": "Basic directory structure established.",
            "suggested_roadmap_json": ["Add comprehensive unit tests", "Improve documentation in README"],
            "maturity_level": "Developing",
            "resume_value_score": 50,
        }

    # 4. Save/Update AIReport record
    report_select = await db.execute(
        select(AIReport).where(AIReport.repository_id == repo.id)
    )
    report = report_select.scalar_one_or_none()
    if not report:
        report = AIReport(repository_id=repo.id)
        db.add(report)

    report.purpose = data.get("purpose", "")
    report.strengths_json = data.get("strengths_json", [])
    report.weaknesses_json = data.get("weaknesses_json", [])
    report.missing_json = data.get("missing_json", [])
    report.architecture_review = data.get("architecture_review", "")
    report.suggested_roadmap_json = data.get("suggested_roadmap_json", [])
    report.maturity_level = data.get("maturity_level", "Developing")
    report.resume_value_score = int(data.get("resume_value_score", 50))
    report.model_used = llm.model_name
    report.computed_at = datetime.now(UTC).replace(tzinfo=None)

    await db.commit()
    return report


@router.get("/doctor/{repository_id}")
async def get_repository_doctor(
    repository_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the existing AI diagnostic report for a repository if any."""
    repo = await db.get(Repository, repository_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found.")

    result = await db.execute(
        select(AIReport).where(AIReport.repository_id == repository_id)
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="AI report not generated yet for this repository.")
    return report


@router.get("/portfolio")
async def evaluate_portfolio_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Runs an AI evaluation of the user's complete portfolio.
    Aggregates stats, scores, languages, and security results.
    """
    # Fetch all repositories
    result = await db.execute(
        select(Repository).where(Repository.owner_id == user.id)
    )
    repos = result.scalars().all()

    if not repos:
        return {
            "assessment": "No repositories found. Please sync your GitHub account.",
            "strengths": [],
            "gaps": [],
            "suggestions": [],
            "project_highlights": []
        }

    # Fetch average health scores
    avg_health = await db.scalar(
        select(func.avg(RepositoryScore.health_score))
        .join(Repository, Repository.id == RepositoryScore.repository_id)
        .where(Repository.owner_id == user.id)
    )

    # Fetch security counts
    total_secrets = await db.scalar(
        select(func.sum(SecurityReport.secrets_found))
        .join(Repository, Repository.id == SecurityReport.repository_id)
        .where(Repository.owner_id == user.id)
    )

    # Fetch unique languages
    languages_result = await db.execute(
        select(Repository.primary_language, func.count())
        .where(Repository.owner_id == user.id)
        .group_by(Repository.primary_language)
    )
    languages = {r[0]: r[1] for r in languages_result.all() if r[0]}

    context = {
        "user": user.username,
        "total_projects": len(repos),
        "average_repository_health_score": float(avg_health or 0),
        "total_secrets_found": int(total_secrets or 0),
        "languages_distribution": languages,
        "projects": [
            {
                "name": r.name,
                "description": r.description or "",
                "language": r.primary_language or "None",
                "stars": r.stars,
                "commit_count": r.commit_count,
                "has_tests": r.has_tests,
                "has_ci": r.has_ci
            } for r in repos[:15] # limit context size
        ]
    }

    prompt = f"""
Evaluate this software engineering portfolio stats context:
{json.dumps(context, indent=2)}

Act as a Tech Recruiter and Technical Director. Provide a professional, encouraging portfolio review.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrapping other than plain JSON.

JSON Schema:
{{
  "assessment": "High-level summary of their engineering competency, language focus, and project depth",
  "strengths": ["Key strength 1 (e.g. good diversity of tech stack, strong activity)", "Key strength 2"],
  "gaps": ["Key gap 1 (e.g. lack of testing, weak descriptions, no CI pipelines)", "Key gap 2"],
  "suggestions": ["Actionable improvement suggestion 1", "Actionable suggestion 2"],
  "project_highlights": ["Highlight for project X (e.g. high code health, star count)", "Highlight for project Y"]
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        content_cleaned = clean_json_markdown(response.content)
        data = json.loads(content_cleaned)
    except Exception as e:
        logger.error("Portfolio review failed: %s", str(e))
        data = {
            "assessment": "Your portfolio shows solid foundational code. Continue building and documenting.",
            "strengths": ["Diverse programming language usage"],
            "gaps": ["Need more complete documentation or unit testing"],
            "suggestions": ["Run Repository Doctor scans on individual projects for detailed suggestions"],
            "project_highlights": []
        }

    return data


class PDFResume(FPDF):
    def header(self):
        # We handle header spacing and styling
        pass

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


@router.get("/resume/download")
async def download_resume_pdf(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generates and downloads a custom, professional single-page resume PDF
    aggregating details from the user's top GitSense repositories.
    """
    # 1. Fetch connected Github Account and Profile
    github_account = await db.scalar(
        select(GithubAccount).where(GithubAccount.user_id == user.id)
    )
    profile_url = github_account.profile_url if github_account else f"https://github.com/{user.username}"
    bio = github_account.bio if github_account else "Software Engineer"

    # 2. Fetch top 3 repositories by health score or stars
    result = await db.execute(
        select(Repository)
        .join(RepositoryScore, RepositoryScore.repository_id == Repository.id)
        .where(Repository.owner_id == user.id)
        .order_by(RepositoryScore.health_score.desc(), Repository.stars.desc())
        .limit(3)
    )
    top_repos = result.scalars().all()

    # 3. Fetch all languages
    languages_result = await db.scalars(
        select(Repository.primary_language)
        .where(Repository.owner_id == user.id, Repository.primary_language != None)
    )
    skills = list(set(languages_result.all()))

    # 4. Generate professional bullet points via LLM
    repos_context = []
    for r in top_repos:
        repos_context.append({
            "name": r.name,
            "description": r.description or "",
            "language": r.primary_language or "Code",
            "commits": r.commit_count,
            "topics": r.topics or []
        })

    prompt = f"""
Translate these coding repositories into highly professional resume project experiences:
{json.dumps(repos_context, indent=2)}

Create content for:
1. Professional Summary (2 sentences max)
2. For each project, write 2 bullet points describing key accomplishments using action verbs (e.g., 'Engineered', 'Optimized', 'Integrated').

Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "summary": "Full professional summary text",
  "projects": {{
    "project_name_1": ["Bullet point 1", "Bullet point 2"],
    "project_name_2": ["Bullet point 1", "Bullet point 2"]
  }}
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        content_cleaned = clean_json_markdown(response.content)
        resume_data = json.loads(content_cleaned)
    except Exception as e:
        logger.error("LLM Resume bullet point generation failed: %s", str(e))
        resume_data = {
            "summary": f"Talented software developer active on GitHub. Experienced with {', '.join(skills[:4])}.",
            "projects": {
                r.name: [
                    f"Developed project in {r.primary_language} incorporating key modular systems.",
                    f"Managed commits and active updates, keeping track of deployment metrics."
                ] for r in top_repos
            }
        }

    # 5. Build PDF using fpdf2
    pdf = PDFResume(format="A4")
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    
    # Header Section
    pdf.set_font("helvetica", "B", 20)
    pdf.cell(0, 10, user.username.capitalize(), ln=True, align="C")
    
    pdf.set_font("helvetica", "", 10)
    pdf.cell(0, 5, f"GitHub: {profile_url} | Email: {user.email}", ln=True, align="C")
    
    # Thin divider
    pdf.set_draw_color(180, 180, 180)
    pdf.line(15, 32, 195, 32)
    pdf.ln(10)

    # Professional Summary Section
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 6, "PROFESSIONAL SUMMARY", ln=True)
    pdf.set_font("helvetica", "", 10)
    pdf.multi_cell(0, 5, resume_data.get("summary", ""))
    pdf.ln(5)

    # Technical Skills Section
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 6, "TECHNICAL SKILLS", ln=True)
    pdf.set_font("helvetica", "", 10)
    skills_text = ", ".join(skills) if skills else "Software Engineering"
    pdf.multi_cell(0, 5, skills_text)
    pdf.ln(5)

    # Projects Experience Section
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 6, "FEATURED OPEN SOURCE PROJECTS", ln=True)
    pdf.ln(2)

    projects_bullets = resume_data.get("projects", {})
    for r in top_repos:
        pdf.set_font("helvetica", "B", 10)
        lang_str = f" ({r.primary_language})" if r.primary_language else ""
        pdf.cell(0, 5, f"{r.name}{lang_str} - GitHub Contributor", ln=True)
        
        pdf.set_font("helvetica", "", 10)
        bullets = projects_bullets.get(r.name, [
            f"Developed project in {r.primary_language or 'code'} and pushed revisions.",
            f"Structured code flow, addressing issues and forks."
        ])
        
        for b in bullets:
            pdf.cell(5, 5, "", ln=False) # indent
            # bullet circle bullet
            pdf.cell(5, 5, chr(149), ln=False)
            pdf.multi_cell(0, 5, b)
        pdf.ln(3)

    # Stream the PDF response
    pdf_buffer = BytesIO()
    pdf.output(pdf_buffer)
    pdf_buffer.seek(0)

    headers = {
        "Content-Disposition": f"attachment; filename={user.username}_resume.pdf"
    }
    return StreamingResponse(pdf_buffer, media_type="application/pdf", headers=headers)
