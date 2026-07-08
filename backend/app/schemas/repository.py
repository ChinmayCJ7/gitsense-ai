from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RepositoryScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    health_score: int
    readme_score: int
    license_score: int
    documentation_score: int
    security_score: int
    activity_score: int
    structure_score: int
    recommendation: str


class RepositoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    full_name: str
    description: str | None
    is_private: bool
    is_archived: bool
    is_fork: bool
    stars: int
    forks: int
    open_issues: int
    primary_language: str | None
    has_readme: bool
    has_docker: bool
    has_ci: bool
    has_tests: bool
    pushed_at: datetime | None
    score: RepositoryScoreOut | None = None


class DashboardSummaryOut(BaseModel):
    total_repositories: int
    public_repositories: int
    private_repositories: int
    archived_repositories: int
    empty_repositories: int
    forked_repositories: int
    total_stars: int
    total_forks: int
    total_open_issues: int
    top_languages: list[dict]
