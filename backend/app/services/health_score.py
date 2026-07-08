"""
Repository Health Score (0-100).

Deterministic, explainable scoring — no AI call needed for this one, so it's fast,
free, and reproducible. The AI Report ("Repository Doctor") builds on top of this
with a qualitative LLM pass; this score is the quantitative backbone.

Weight rationale: documentation and security are what recruiters and collaborators
actually judge a repo on first, so they're weighted highest.
"""
from datetime import datetime, timedelta

from app.models.models import Repository, RepoRecommendation

WEIGHTS = {
    "readme": 20,
    "license": 10,
    "documentation": 15,
    "security": 20,
    "activity": 15,
    "structure": 20,
}


def _readme_score(repo: Repository) -> int:
    return WEIGHTS["readme"] if repo.has_readme else 0


def _license_score(repo: Repository) -> int:
    return WEIGHTS["license"] if repo.license_name else 0


def _documentation_score(repo: Repository) -> int:
    score = 0
    if repo.description:
        score += WEIGHTS["documentation"] * 0.4
    if repo.topics:
        score += WEIGHTS["documentation"] * 0.3
    if repo.has_readme:
        score += WEIGHTS["documentation"] * 0.3
    return round(score)


def _security_score(repo: Repository, secrets_found: int, vulnerable_deps: int) -> int:
    if secrets_found > 0:
        return 0
    penalty = min(vulnerable_deps * 4, WEIGHTS["security"])
    return WEIGHTS["security"] - penalty


def _activity_score(repo: Repository) -> int:
    if not repo.pushed_at:
        return 0
    days_since_push = (datetime.utcnow() - repo.pushed_at).days
    if days_since_push <= 30:
        return WEIGHTS["activity"]
    if days_since_push <= 90:
        return round(WEIGHTS["activity"] * 0.7)
    if days_since_push <= 365:
        return round(WEIGHTS["activity"] * 0.3)
    return 0


def _structure_score(repo: Repository) -> int:
    score = 0
    if repo.has_ci:
        score += WEIGHTS["structure"] * 0.4
    if repo.has_docker:
        score += WEIGHTS["structure"] * 0.3
    if repo.has_tests:
        score += WEIGHTS["structure"] * 0.3
    return round(score)


def _recommendation_for(total: int, is_empty: bool) -> RepoRecommendation:
    if is_empty:
        return RepoRecommendation.ARCHIVE
    if total < 25:
        return RepoRecommendation.ARCHIVE
    return RepoRecommendation.KEEP


def compute_health_score(
    repo: Repository,
    *,
    secrets_found: int = 0,
    vulnerable_deps: int = 0,
    is_empty: bool = False,
) -> dict:
    """Returns a breakdown dict ready to persist into RepositoryScore."""
    readme = _readme_score(repo)
    license_ = _license_score(repo)
    documentation = _documentation_score(repo)
    security = _security_score(repo, secrets_found, vulnerable_deps)
    activity = _activity_score(repo)
    structure = _structure_score(repo)

    total = readme + license_ + documentation + security + activity + structure
    total = max(0, min(100, total))

    return {
        "health_score": total,
        "readme_score": readme,
        "license_score": license_,
        "documentation_score": documentation,
        "security_score": security,
        "activity_score": activity,
        "structure_score": structure,
        "recommendation": _recommendation_for(total, is_empty),
    }
