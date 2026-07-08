"""GitHub OAuth Web Application Flow — no paid GitHub App required."""
import httpx

from app.core.config import settings

GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"


def build_authorize_url(state: str) -> str:
    params = (
        f"client_id={settings.GITHUB_CLIENT_ID}"
        f"&redirect_uri={settings.GITHUB_OAUTH_REDIRECT_URI}"
        f"&scope=read:user,repo"
        f"&state={state}"
    )
    return f"{GITHUB_AUTHORIZE_URL}?{params}"


async def exchange_code_for_token(code: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            GITHUB_TOKEN_URL,
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_OAUTH_REDIRECT_URI,
            },
        )
        resp.raise_for_status()
        return resp.json()  # {access_token, scope, token_type}


async def fetch_github_profile(access_token: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.GITHUB_API_BASE_URL}/user",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()


async def fetch_user_repositories(access_token: str, page: int = 1, per_page: int = 100) -> list[dict]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.GITHUB_API_BASE_URL}/user/repos",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"page": page, "per_page": per_page, "sort": "updated", "affiliation": "owner"},
        )
        resp.raise_for_status()
        return resp.json()


async def fetch_repo_languages(access_token: str, full_name: str) -> dict[str, int]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/languages",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()
