"""
Normalized PostgreSQL schema (SQLAlchemy 2.0 style, typed).

Entity overview
----------------
User              -> platform account (email/password OR github-only)
GithubAccount     -> 1:1 link between User and their GitHub identity
Repository        -> 1 row per GitHub repo synced for a user
Commit            -> lightweight commit metadata (not full diffs)
Language          -> normalized language lookup table
RepositoryLanguage-> many-to-many: repo <-> language with byte counts
RepositoryAnalytics -> derived metrics (stars/forks/commit counts over time)
SecurityReport    -> latest security scan result per repository
AIReport          -> "Repository Doctor" AI-generated report per repository
RepositoryScore   -> health + portfolio scoring breakdown
UserSettings      -> per-user preferences (AI provider, theme, notifications)
SyncHistory       -> audit log of each GitHub data sync run
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class SyncStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class RiskLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class RepoRecommendation(str, enum.Enum):
    KEEP = "keep"
    ARCHIVE = "archive"
    DELETE = "delete"
    MERGE = "merge"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    github_account: Mapped["GithubAccount | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    settings: Mapped["UserSettings | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    repositories: Mapped[list["Repository"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    sync_history: Mapped[list["SyncHistory"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class GithubAccount(Base):
    __tablename__ = "github_accounts"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    github_id: Mapped[int] = mapped_column(Integer, unique=True, index=True)
    username: Mapped[str] = mapped_column(String(255), index=True)
    access_token_encrypted: Mapped[str] = mapped_column(Text)  # encrypted at rest
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    scopes: Mapped[str | None] = mapped_column(String(512), nullable=True)
    profile_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    public_repos_count: Mapped[int] = mapped_column(Integer, default=0)
    followers: Mapped[int] = mapped_column(Integer, default=0)
    following: Mapped[int] = mapped_column(Integer, default=0)
    connected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="github_account")


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("owner_id", "github_repo_id", name="uq_owner_repo"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE")
    )
    github_repo_id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(255), index=True)
    full_name: Mapped[str] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False)
    is_fork: Mapped[bool] = mapped_column(Boolean, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    default_branch: Mapped[str] = mapped_column(String(255), default="main")
    topics: Mapped[list | None] = mapped_column(JSON, nullable=True)
    license_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    has_readme: Mapped[bool] = mapped_column(Boolean, default=False)
    has_docker: Mapped[bool] = mapped_column(Boolean, default=False)
    has_ci: Mapped[bool] = mapped_column(Boolean, default=False)
    has_tests: Mapped[bool] = mapped_column(Boolean, default=False)
    stars: Mapped[int] = mapped_column(Integer, default=0)
    forks: Mapped[int] = mapped_column(Integer, default=0)
    open_issues: Mapped[int] = mapped_column(Integer, default=0)
    size_kb: Mapped[int] = mapped_column(Integer, default=0)
    file_count: Mapped[int] = mapped_column(Integer, default=0)
    commit_count: Mapped[int] = mapped_column(Integer, default=0)
    primary_language: Mapped[str | None] = mapped_column(String(100), nullable=True)
    pushed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    github_created_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    owner: Mapped["User"] = relationship(back_populates="repositories")
    languages: Mapped[list["RepositoryLanguage"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )
    analytics: Mapped["RepositoryAnalytics | None"] = relationship(
        back_populates="repository",
        uselist=False,
        cascade="all, delete-orphan",
        foreign_keys="RepositoryAnalytics.repository_id",
    )
    security_report: Mapped["SecurityReport | None"] = relationship(
        back_populates="repository", uselist=False, cascade="all, delete-orphan"
    )
    ai_report: Mapped["AIReport | None"] = relationship(
        back_populates="repository", uselist=False, cascade="all, delete-orphan"
    )
    score: Mapped["RepositoryScore | None"] = relationship(
        back_populates="repository", uselist=False, cascade="all, delete-orphan"
    )
    commits: Mapped[list["Commit"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class Language(Base):
    __tablename__ = "languages"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)

    repositories: Mapped[list["RepositoryLanguage"]] = relationship(back_populates="language")


class RepositoryLanguage(Base):
    """Join table: bytes of each language detected per repository."""
    __tablename__ = "repository_languages"
    __table_args__ = (UniqueConstraint("repository_id", "language_id", name="uq_repo_lang"),)

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE")
    )
    language_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("languages.id", ondelete="CASCADE")
    )
    bytes_count: Mapped[int] = mapped_column(Integer, default=0)

    repository: Mapped["Repository"] = relationship(back_populates="languages")
    language: Mapped["Language"] = relationship(back_populates="repositories")


class Commit(Base):
    """Lightweight commit metadata — no diffs/content stored."""
    __tablename__ = "commits"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE")
    )
    sha: Mapped[str] = mapped_column(String(40), index=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    author_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    additions: Mapped[int] = mapped_column(Integer, default=0)
    deletions: Mapped[int] = mapped_column(Integer, default=0)
    committed_at: Mapped[datetime] = mapped_column(DateTime)

    repository: Mapped["Repository"] = relationship(back_populates="commits")


class RepositoryAnalytics(Base):
    """Derived/aggregated metrics used to power dashboard charts."""
    __tablename__ = "repository_analytics"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True
    )
    commit_frequency_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    contributor_count: Mapped[int] = mapped_column(Integer, default=0)
    star_history_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_empty: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate_of_repo_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id"), nullable=True
    )
    duplicate_similarity: Mapped[float | None] = mapped_column(Float, nullable=True)
    embedding_json: Mapped[list | None] = mapped_column(JSON, nullable=True)  # sentence-transformer vector
    cluster_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    repository: Mapped["Repository"] = relationship(
        back_populates="analytics", foreign_keys="RepositoryAnalytics.repository_id"
    )


class SecurityReport(Base):
    __tablename__ = "security_reports"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True
    )
    risk_level: Mapped[RiskLevel] = mapped_column(Enum(RiskLevel), default=RiskLevel.LOW)
    secrets_found: Mapped[int] = mapped_column(Integer, default=0)
    vulnerable_dependencies: Mapped[int] = mapped_column(Integer, default=0)
    findings_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    scanned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship(back_populates="security_report")


class AIReport(Base):
    """'Repository Doctor' output."""
    __tablename__ = "ai_reports"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True
    )
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    strengths_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    weaknesses_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    missing_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    architecture_review: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_roadmap_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    maturity_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    resume_value_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    model_used: Mapped[str | None] = mapped_column(String(100), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship(back_populates="ai_report")


class RepositoryScore(Base):
    __tablename__ = "repository_scores"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    repository_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("repositories.id", ondelete="CASCADE"), unique=True
    )
    health_score: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    readme_score: Mapped[int] = mapped_column(Integer, default=0)
    license_score: Mapped[int] = mapped_column(Integer, default=0)
    documentation_score: Mapped[int] = mapped_column(Integer, default=0)
    security_score: Mapped[int] = mapped_column(Integer, default=0)
    activity_score: Mapped[int] = mapped_column(Integer, default=0)
    structure_score: Mapped[int] = mapped_column(Integer, default=0)
    recommendation: Mapped[RepoRecommendation] = mapped_column(
        Enum(RepoRecommendation), default=RepoRecommendation.KEEP
    )
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship(back_populates="score")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    theme: Mapped[str] = mapped_column(String(20), default="dark")
    preferred_ai_provider: Mapped[str] = mapped_column(String(50), default="ollama")
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_sync_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_sync_interval_hours: Mapped[int] = mapped_column(Integer, default=24)

    user: Mapped["User"] = relationship(back_populates="settings")


class SyncHistory(Base):
    __tablename__ = "sync_history"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE")
    )
    status: Mapped[SyncStatus] = mapped_column(Enum(SyncStatus), default=SyncStatus.PENDING)
    repos_synced: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped["User"] = relationship(back_populates="sync_history")
