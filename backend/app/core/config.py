"""
Centralized application configuration.
All values are loaded from environment variables (.env in local dev).
Nothing here is a paid/AWS dependency — Supabase Postgres + free-tier hosts only.
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- App ---
    APP_NAME: str = "GitSense AI"
    ENV: Literal["local", "staging", "production"] = "local"
    API_V1_PREFIX: str = "/api/v1"
    FRONTEND_URL: str = "http://localhost:5173"
    BACKEND_URL: str = "http://localhost:8000"

    # --- Database (Supabase Postgres) ---
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/gitsense"
    )

    # --- Redis (Upstash, optional) ---
    REDIS_URL: str | None = None

    # --- Auth / JWT ---
    JWT_SECRET_KEY: str = Field(default="change-me-in-prod")
    JWT_ALGORITHM: str = "HS256"
    ENCRYPTION_KEY: str = Field(default="")  # 32-byte urlsafe-base64 Fernet key, set in prod
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 1 day
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # --- GitHub OAuth ---
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/github/callback"
    GITHUB_API_BASE_URL: str = "https://api.github.com"

    # --- AI provider (swap freely between Ollama / OpenAI-compatible / Gemini) ---
    AI_PROVIDER: Literal["ollama", "openai", "gemini", "litellm"] = "ollama"
    AI_MODEL_NAME: str = "llama3.1"
    AI_API_BASE: str | None = "http://ollama:11434"  # default for Ollama service in Docker
    AI_API_KEY: str | None = None

    # --- Rate limiting / sync ---
    GITHUB_SYNC_MAX_REPOS_PER_RUN: int = 200
    GITHUB_API_RATE_LIMIT_BUFFER: int = 50


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
