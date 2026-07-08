"""Authentication endpoints: GitHub OAuth login + JWT session issuance."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.models import GithubAccount, User
from app.security.encryption import encrypt_token
from app.security.jwt import create_access_token, create_refresh_token
from app.services import github_oauth

router = APIRouter(prefix="/auth", tags=["Authentication"])

# In production, store `state` server-side (Redis) keyed by a short-lived session id
# instead of trusting an in-memory set — this is a minimal placeholder for local dev.
_pending_states: set[str] = set()


@router.get("/github/login")
async def github_login():
    """Redirect the user to GitHub's OAuth consent screen."""
    state = secrets.token_urlsafe(24)
    _pending_states.add(state)
    return RedirectResponse(url=github_oauth.build_authorize_url(state))


@router.get("/github/callback")
async def github_callback(
    code: str,
    state: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Handle GitHub's redirect back, exchange code, upsert user, issue JWT."""
    if state not in _pending_states:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid OAuth state")
    _pending_states.discard(state)

    token_data = await github_oauth.exchange_code_for_token(code)
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "GitHub token exchange failed")

    profile = await github_oauth.fetch_github_profile(access_token)

    result = await db.execute(
        select(GithubAccount).where(GithubAccount.github_id == profile["id"])
    )
    github_account = result.scalar_one_or_none()

    if github_account is None:
        user = User(
            email=profile.get("email") or f"{profile['login']}@users.noreply.github.com",
            full_name=profile.get("name"),
            avatar_url=profile.get("avatar_url"),
        )
        db.add(user)
        await db.flush()  # get user.id

        github_account = GithubAccount(
            user_id=user.id,
            github_id=profile["id"],
            username=profile["login"],
            access_token_encrypted=encrypt_token(access_token),
            scopes=token_data.get("scope", ""),
            profile_url=profile.get("html_url"),
            bio=profile.get("bio"),
            public_repos_count=profile.get("public_repos", 0),
            followers=profile.get("followers", 0),
            following=profile.get("following", 0),
        )
        db.add(github_account)
    else:
        github_account.access_token_encrypted = encrypt_token(access_token)
        github_account.public_repos_count = profile.get("public_repos", 0)
        user = await db.get(User, github_account.user_id)

    await db.commit()

    # Automatically trigger repository sync on login callback
    try:
        from app.models.models import SyncHistory, SyncStatus
        from app.api.v1.repositories import run_manual_sync_background
        from datetime import datetime, UTC

        # Check if a sync is already running
        existing = await db.scalar(
            select(SyncHistory)
            .where(SyncHistory.user_id == user.id, SyncHistory.status == SyncStatus.RUNNING)
        )
        if not existing:
            sync_log = SyncHistory(
                user_id=user.id,
                status=SyncStatus.RUNNING,
                started_at=datetime.now(UTC).replace(tzinfo=None),
            )
            db.add(sync_log)
            await db.commit()

            background_tasks.add_task(run_manual_sync_background, user.id, sync_log.id)
    except Exception as sync_trigger_err:
        # Don't let sync triggering block login
        import logging
        logging.getLogger(__name__).warning("Failed to auto-trigger sync on login: %s", sync_trigger_err)

    jwt_access = create_access_token(subject=user.id)
    jwt_refresh = create_refresh_token(subject=user.id)

    # Redirect back to the frontend with tokens (or set httpOnly cookies instead)
    redirect_url = (
        f"{settings.FRONTEND_URL}/auth/callback"
        f"?access_token={jwt_access}&refresh_token={jwt_refresh}"
    )
    return RedirectResponse(url=redirect_url)
