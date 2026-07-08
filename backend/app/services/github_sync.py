import re
import logging
from datetime import datetime, UTC
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.security.encryption import decrypt_token
from app.models.models import (
    User,
    GithubAccount,
    Repository,
    Language,
    RepositoryLanguage,
    Commit,
    RepositoryAnalytics,
    RepositoryScore,
    SyncHistory,
    SyncStatus,
    SecurityReport,
)
from app.services.health_score import compute_health_score

logger = logging.getLogger(__name__)


def is_repository_empty(file_count: int, has_readme: bool, commit_count: int) -> bool:
    """
    Empty Repository Detector: rule-based logic.
    A repo is empty if it has 0 commits, 0 files, or is README-only.
    """
    if commit_count == 0:
        return True
    if file_count == 0:
        return True
    if file_count <= 1 and has_readme:
        return True
    return False


async def make_github_request(
    client: httpx.AsyncClient, url: str, access_token: str, params: dict = None
) -> tuple[httpx.Response, any]:
    """Helper to call GitHub API, respecting rate limits dynamically."""
    resp = await client.get(
        url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        params=params,
        timeout=15.0,
    )
    
    # Respect rate limits
    remaining = int(resp.headers.get("X-RateLimit-Remaining", 5000))
    if remaining < settings.GITHUB_API_RATE_LIMIT_BUFFER:
        logger.warning("GitHub API rate limit remaining (%d) is below buffer (%d)", remaining, settings.GITHUB_API_RATE_LIMIT_BUFFER)
        raise Exception("GitHub API rate limit buffer exceeded. Sync halted.")
        
    resp.raise_for_status()
    return resp, resp.json()


async def get_total_count_from_link(
    client: httpx.AsyncClient, url: str, access_token: str
) -> int:
    """Helper to extract total count of pages/items from Link header using 1 page size pagination trick."""
    try:
        resp, items = await make_github_request(client, url, access_token, params={"per_page": 1})
        link_header = resp.headers.get("Link")
        if not link_header:
            return len(items)
        # Parse link header e.g. <...page=12>; rel="last"
        for part in link_header.split(","):
            if 'rel="last"' in part:
                match = re.search(r"[?&]page=(\d+)", part)
                if match:
                    return int(match.group(1))
        return len(items)
    except Exception:
        return 0


async def sync_user_github_data(db: AsyncSession, user_id: str, sync_log_id: str = None) -> str:
    """Performs full sync of a user's GitHub repositories, languages, commits, analytics, and scores."""
    if sync_log_id:
        sync_log = await db.get(SyncHistory, sync_log_id)
        if not sync_log:
            raise Exception(f"Sync history log {sync_log_id} not found.")
    else:
        # Find active SyncHistory in RUNNING status to avoid double sync
        existing_sync = await db.scalar(
            select(SyncHistory)
            .where(SyncHistory.user_id == user_id, SyncHistory.status == SyncStatus.RUNNING)
        )
        if existing_sync:
            logger.info("Sync already running for user %s. Aborting.", user_id)
            return existing_sync.id

        # Initialize SyncHistory log
        sync_log = SyncHistory(
            user_id=user_id,
            status=SyncStatus.RUNNING,
            started_at=datetime.now(UTC).replace(tzinfo=None),
        )
        db.add(sync_log)
        await db.commit()

    try:
        # Retrieve user and credentials
        github_account = await db.scalar(
            select(GithubAccount).where(GithubAccount.user_id == user_id)
        )
        if not github_account:
            raise Exception("No GitHub account connected for this user.")

        access_token = decrypt_token(github_account.access_token_encrypted)

        async with httpx.AsyncClient() as client:
            # Fetch repositories list
            repos_to_sync = []
            page = 1
            while len(repos_to_sync) < settings.GITHUB_SYNC_MAX_REPOS_PER_RUN:
                url = f"{settings.GITHUB_API_BASE_URL}/user/repos"
                _, page_repos = await make_github_request(
                    client,
                    url,
                    access_token,
                    params={"page": page, "per_page": 100, "sort": "updated", "affiliation": "owner"},
                )
                if not page_repos:
                    break
                repos_to_sync.extend(page_repos)
                page += 1
                if len(page_repos) < 100:
                    break

            # Limit to the max allowed repos per run
            repos_to_sync = repos_to_sync[:settings.GITHUB_SYNC_MAX_REPOS_PER_RUN]
            repos_synced_count = 0

            for repo_data in repos_to_sync:
                github_repo_id = repo_data["id"]
                full_name = repo_data["full_name"]
                default_branch = repo_data.get("default_branch", "main")

                # 1. Fetch File Tree (to analyze folder contents, readme, tests, docker, CI etc.)
                file_count = 0
                has_readme = False
                has_docker = False
                has_ci = False
                has_tests = False

                try:
                    tree_url = f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/git/trees/{default_branch}"
                    _, tree_data = await make_github_request(
                        client, tree_url, access_token, params={"recursive": "1"}
                    )
                    tree_items = tree_data.get("tree", [])
                    blobs = [item for item in tree_items if item.get("type") == "blob"]
                    file_count = len(blobs)
                    
                    for item in tree_items:
                        path = item.get("path", "").lower()
                        # Detect readme
                        if path == "readme.md" or path.startswith("readme"):
                            has_readme = True
                        # Detect Docker
                        if "dockerfile" in path or "docker-compose" in path:
                            has_docker = True
                        # Detect CI/CD config
                        if ".github/workflows/" in path or path in (".gitlab-ci.yml", ".travis.yml"):
                            has_ci = True
                        # Detect Tests
                        if "test" in path:
                            has_tests = True
                except Exception as tree_err:
                    logger.debug("Failed to fetch tree for %s: %s", full_name, str(tree_err))
                    # Fallback values are 0 / False

                # 2. Fetch Total Commit Count
                commit_count = await get_total_count_from_link(
                    client, f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/commits", access_token
                )

                # 3. Fetch Total Contributor Count
                contributor_count = await get_total_count_from_link(
                    client, f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/contributors", access_token
                )

                # 4. Fetch Languages
                languages_data = {}
                primary_language = None
                try:
                    lang_url = f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/languages"
                    _, languages_data = await make_github_request(client, lang_url, access_token)
                    if languages_data:
                        primary_language = max(languages_data, key=languages_data.get)
                except Exception as lang_err:
                    logger.debug("Failed to fetch languages for %s: %s", full_name, str(lang_err))

                # 5. Fetch Latest Commits Metadata
                latest_commits = []
                try:
                    commits_url = f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/commits"
                    _, commits_list = await make_github_request(
                        client, commits_url, access_token, params={"per_page": 30}
                    )
                    
                    # Fetch detailed info (additions/deletions) for the top 5 commits
                    for idx, commit_meta in enumerate(commits_list[:30]):
                        sha = commit_meta["sha"]
                        message = commit_meta.get("commit", {}).get("message")
                        author_name = commit_meta.get("commit", {}).get("author", {}).get("name")
                        committed_date_str = commit_meta.get("commit", {}).get("author", {}).get("date")
                        
                        committed_at = datetime.now(UTC).replace(tzinfo=None)
                        if committed_date_str:
                            try:
                                committed_at = datetime.fromisoformat(committed_date_str.replace("Z", "+00:00")).replace(tzinfo=None)
                            except ValueError:
                                pass

                        additions = 0
                        deletions = 0

                        # Fetch detail for top 5 to respect rate limit
                        if idx < 5:
                            try:
                                detail_url = f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/commits/{sha}"
                                _, detail_data = await make_github_request(client, detail_url, access_token)
                                stats = detail_data.get("stats", {})
                                additions = stats.get("additions", 0)
                                deletions = stats.get("deletions", 0)
                            except Exception as detail_err:
                                logger.debug("Failed to fetch commit details for %s: %s", sha, str(detail_err))

                        latest_commits.append({
                            "sha": sha,
                            "message": message,
                            "author_name": author_name,
                            "committed_at": committed_at,
                            "additions": additions,
                            "deletions": deletions,
                        })
                except Exception as commits_err:
                    logger.debug("Failed to fetch commits list for %s: %s", full_name, str(commits_err))

                # Check empty repo rules
                is_empty = is_repository_empty(file_count, has_readme, commit_count)

                # 6. Database Upsert for Repository
                repo_select = await db.execute(
                    select(Repository).where(
                        Repository.owner_id == user_id,
                        Repository.github_repo_id == github_repo_id,
                    )
                )
                repo = repo_select.scalar_one_or_none()

                license_name = repo_data.get("license", {}).get("name") if repo_data.get("license") else None
                pushed_at = None
                if repo_data.get("pushed_at"):
                    pushed_at = datetime.fromisoformat(repo_data["pushed_at"].replace("Z", "+00:00")).replace(tzinfo=None)
                github_created_at = None
                if repo_data.get("created_at"):
                    github_created_at = datetime.fromisoformat(repo_data["created_at"].replace("Z", "+00:00")).replace(tzinfo=None)

                if not repo:
                    repo = Repository(
                        owner_id=user_id,
                        github_repo_id=github_repo_id,
                    )
                    db.add(repo)

                repo.name = repo_data["name"]
                repo.full_name = full_name
                repo.description = repo_data.get("description")
                repo.is_private = repo_data.get("private", False)
                repo.is_fork = repo_data.get("fork", False)
                repo.is_archived = repo_data.get("archived", False)
                repo.default_branch = default_branch
                repo.topics = repo_data.get("topics", [])
                repo.license_name = license_name
                repo.has_readme = has_readme
                repo.has_docker = has_docker
                repo.has_ci = has_ci
                repo.has_tests = has_tests
                repo.stars = repo_data.get("stargazers_count", 0)
                repo.forks = repo_data.get("forks_count", 0)
                repo.open_issues = repo_data.get("open_issues_count", 0)
                repo.size_kb = repo_data.get("size", 0)
                repo.file_count = file_count
                repo.commit_count = commit_count
                repo.primary_language = primary_language
                repo.pushed_at = pushed_at
                repo.github_created_at = github_created_at
                repo.last_synced_at = datetime.now(UTC).replace(tzinfo=None)

                await db.flush()  # populate repo.id if newly added

                # 7. Upsert Languages & RepositoryLanguage mapping
                # Delete existing languages mapping for this repo
                existing_mappings = await db.scalars(
                    select(RepositoryLanguage).where(RepositoryLanguage.repository_id == repo.id)
                )
                for mapping in existing_mappings:
                    await db.delete(mapping)
                await db.flush()

                for lang_name, bytes_count in languages_data.items():
                    lang_select = await db.execute(
                        select(Language).where(Language.name == lang_name)
                    )
                    language = lang_select.scalar_one_or_none()
                    if not language:
                        language = Language(name=lang_name)
                        db.add(language)
                        await db.flush()
                    
                    repo_lang = RepositoryLanguage(
                        repository_id=repo.id,
                        language_id=language.id,
                        bytes_count=bytes_count,
                    )
                    db.add(repo_lang)

                # 8. Upsert Commits
                # Delete existing commits for this repo (clean sync of latest commits)
                existing_commits = await db.scalars(
                    select(Commit).where(Commit.repository_id == repo.id)
                )
                for c in existing_commits:
                    await db.delete(c)
                await db.flush()

                for commit_info in latest_commits:
                    commit_obj = Commit(
                        repository_id=repo.id,
                        sha=commit_info["sha"],
                        message=commit_info["message"],
                        author_name=commit_info["author_name"],
                        additions=commit_info["additions"],
                        deletions=commit_info["deletions"],
                        committed_at=commit_info["committed_at"],
                    )
                    db.add(commit_obj)

                # 9. Upsert RepositoryAnalytics
                analytics_select = await db.execute(
                    select(RepositoryAnalytics).where(RepositoryAnalytics.repository_id == repo.id)
                )
                analytics = analytics_select.scalar_one_or_none()
                if not analytics:
                    analytics = RepositoryAnalytics(repository_id=repo.id)
                    db.add(analytics)

                analytics.contributor_count = contributor_count
                analytics.is_empty = is_empty
                analytics.updated_at = datetime.now(UTC).replace(tzinfo=None)

                # 10. Upsert RepositoryScore (Health Score)
                report_select = await db.execute(
                    select(SecurityReport).where(SecurityReport.repository_id == repo.id)
                )
                existing_report = report_select.scalar_one_or_none()
                secrets_found = existing_report.secrets_found if existing_report else 0
                vulnerable_deps = existing_report.vulnerable_dependencies if existing_report else 0

                score_data = compute_health_score(
                    repo,
                    secrets_found=secrets_found,
                    vulnerable_deps=vulnerable_deps,
                    is_empty=is_empty
                )
                
                score_select = await db.execute(
                    select(RepositoryScore).where(RepositoryScore.repository_id == repo.id)
                )
                score = score_select.scalar_one_or_none()
                if not score:
                    score = RepositoryScore(repository_id=repo.id)
                    db.add(score)

                score.health_score = score_data["health_score"]
                score.readme_score = score_data["readme_score"]
                score.license_score = score_data["license_score"]
                score.documentation_score = score_data["documentation_score"]
                score.security_score = score_data["security_score"]
                score.activity_score = score_data["activity_score"]
                score.structure_score = score_data["structure_score"]
                score.recommendation = score_data["recommendation"]
                score.computed_at = datetime.now(UTC).replace(tzinfo=None)

                repos_synced_count += 1
                await db.commit()  # commit per repo to avoid losing all progress if one fails

            # Update SyncHistory with success
            sync_log.status = SyncStatus.SUCCESS
            sync_log.repos_synced = repos_synced_count
            sync_log.finished_at = datetime.now(UTC).replace(tzinfo=None)
            await db.commit()
            logger.info("Successfully synced %d repositories for user %s", repos_synced_count, user_id)
            return sync_log.id

    except Exception as e:
        logger.exception("GitHub sync failed for user %s", user_id)
        # Update SyncHistory with failure
        sync_log.status = SyncStatus.FAILED
        sync_log.error_message = str(e)
        sync_log.finished_at = datetime.now(UTC).replace(tzinfo=None)
        await db.commit()
        raise e
