import os
import base64
import logging
import httpx
from collections import Counter
from datetime import datetime, UTC
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity

from app.core.config import settings
from app.security.encryption import decrypt_token
from app.models.models import Repository, GithubAccount, RepositoryAnalytics, RepositoryScore
from app.services.github_sync import make_github_request

logger = logging.getLogger(__name__)

_model = None


def get_embedding_model():
    """Lazy-loads and caches the SentenceTransformer model."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info("Initializing SentenceTransformer model 'all-MiniLM-L6-v2'...")
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def get_text_embedding(text: str) -> list[float]:
    """Generates a 384-dimensional vector embedding for the input text."""
    model = get_embedding_model()
    # clean text
    text_clean = text.strip()
    if not text_clean:
        return [0.0] * 384
    embedding = model.encode(text_clean)
    return embedding.tolist()


async def fetch_repo_readme(client: httpx.AsyncClient, full_name: str, access_token: str) -> str:
    """Helper to fetch and base64 decode a repository's README file from GitHub."""
    try:
        url = f"{settings.GITHUB_API_BASE_URL}/repos/{full_name}/readme"
        resp, data = await make_github_request(client, url, access_token)
        content_b64 = data.get("content", "")
        if content_b64:
            # Clean up newlines in base64 string
            cleaned_b64 = content_b64.replace("\n", "").replace("\r", "")
            return base64.b64decode(cleaned_b64).decode("utf-8", errors="ignore")
    except Exception as e:
        logger.debug("Failed to fetch README for %s: %s", full_name, str(e))
    return ""


def generate_cluster_label(repos_in_cluster: list[Repository], cluster_idx: int) -> str:
    """Generates a descriptive category label for a cluster of repositories."""
    if not repos_in_cluster:
        return f"Category {cluster_idx + 1}"

    # Extract languages and topics
    languages = [r.primary_language for r in repos_in_cluster if r.primary_language]
    all_topics = []
    for r in repos_in_cluster:
        if r.topics:
            all_topics.extend([t.lower() for t in r.topics])

    # Count frequencies
    lang_counter = Counter(languages)
    topic_counter = Counter(all_topics)

    most_common_lang = lang_counter.most_common(1)[0][0] if lang_counter else None
    top_topics = [t[0] for t in topic_counter.most_common(3)]

    # Rule-based categorization
    if most_common_lang:
        lang_lower = most_common_lang.lower()
        if lang_lower == "python":
            if any(t in top_topics for t in ["machine-learning", "data-science", "ai", "deep-learning", "notebook"]):
                return "Python & AI/Data Science"
            return "Python Development"
        elif lang_lower in ["javascript", "typescript"]:
            if any(t in top_topics for t in ["react", "vue", "frontend", "nextjs", "angular", "web"]):
                return "Frontend & Web Apps"
            return "JavaScript/TypeScript Projects"
        elif lang_lower in ["html", "css"]:
            return "Static Websites & Design"
        elif lang_lower in ["c", "cpp", "c++", "rust"]:
            return "Systems & Low-level Dev"
        elif lang_lower == "go":
            return "Go Microservices & Backend"
        elif lang_lower == "java":
            return "Java Software Development"
        else:
            return f"{most_common_lang} Projects"

    # Fallback to top topics or default name
    if top_topics:
        return f"{top_topics[0].capitalize()} Projects"

    return f"Category {cluster_idx + 1}"


async def generate_embeddings_for_user_repos(db: AsyncSession, user_id: str):
    """Ensures all of a user's repositories have text embeddings calculated and saved."""
    github_account = await db.scalar(
        select(GithubAccount).where(GithubAccount.user_id == user_id)
    )
    if not github_account:
        raise Exception("No GitHub account connected for this user.")

    access_token = decrypt_token(github_account.access_token_encrypted)

    # Fetch all repositories
    result = await db.execute(
        select(Repository).where(Repository.owner_id == user_id)
    )
    repos = result.scalars().all()

    async with httpx.AsyncClient() as client:
        for repo in repos:
            # Check if embedding already exists
            analytics_select = await db.execute(
                select(RepositoryAnalytics).where(RepositoryAnalytics.repository_id == repo.id)
            )
            analytics = analytics_select.scalar_one_or_none()
            
            if analytics and analytics.embedding_json:
                continue  # already generated

            # Fetch README
            readme = ""
            if repo.has_readme:
                readme = await fetch_repo_readme(client, repo.full_name, access_token)

            # Concatenate metadata and README text representation
            topics_str = ", ".join(repo.topics) if repo.topics else ""
            desc_str = repo.description or ""
            text = f"Repository: {repo.name}\nDescription: {desc_str}\nTopics: {topics_str}\n\nREADME:\n{readme}"

            # Generate embedding vector (384 dimensional list of floats)
            embedding = get_text_embedding(text)

            # Save in database
            if not analytics:
                analytics = RepositoryAnalytics(repository_id=repo.id)
                db.add(analytics)

            analytics.embedding_json = embedding
            analytics.updated_at = datetime.now(UTC).replace(tzinfo=None)
            await db.flush()

    await db.commit()


async def cluster_and_detect_duplicates(db: AsyncSession, user_id: str) -> dict:
    """
    Runs cosine similarity for duplicate detection and KMeans for clustering.
    Saves embeddings and cluster labels in RepositoryAnalytics.
    """
    # 1. Guarantee embeddings are populated
    await generate_embeddings_for_user_repos(db, user_id)

    # 2. Fetch all repository analytics and repo objects
    result = await db.execute(
        select(Repository, RepositoryAnalytics)
        .join(RepositoryAnalytics, RepositoryAnalytics.repository_id == Repository.id)
        .where(Repository.owner_id == user_id)
    )
    pairs = result.all()  # list of tuples (Repository, RepositoryAnalytics)

    if not pairs:
        return {"status": "no_repositories", "clusters": [], "duplicates": []}

    # Filter out entries where embedding is not generated
    valid_pairs = [p for p in pairs if p[1].embedding_json is not None]

    if len(valid_pairs) < 2:
        # Cannot form clusters or detect duplicates with less than 2 repositories
        for repo, analytics in valid_pairs:
            analytics.cluster_label = "General"
            analytics.duplicate_of_repo_id = None
            analytics.duplicate_similarity = None
        await db.commit()
        
        return {
            "status": "too_few_repositories",
            "clusters": [{"label": "General", "repositories": [p[0].full_name for p in valid_pairs]}],
            "duplicates": []
        }

    # Extract arrays
    repo_ids = [p[0].id for p in valid_pairs]
    repos_map = {p[0].id: p[0] for p in valid_pairs}
    analytics_map = {p[1].repository_id: p[1] for p in valid_pairs}
    embeddings_list = [p[1].embedding_json for p in valid_pairs]
    embeddings_arr = np.array(embeddings_list, dtype=np.float32)

    # Reset duplicates and labels initially
    for p in valid_pairs:
        p[1].duplicate_of_repo_id = None
        p[1].duplicate_similarity = None
        p[1].cluster_label = None

    # 3. Duplicate Detection via Cosine Similarity
    similarity_matrix = cosine_similarity(embeddings_arr)
    duplicate_threshold = 0.85
    duplicates_detected = []
    
    # Track marked duplicates to avoid transitive chains marking original repos
    marked_duplicates = set()

    n = len(valid_pairs)
    for i in range(n):
        for j in range(i + 1, n):
            sim = float(similarity_matrix[i, j])
            if sim >= duplicate_threshold:
                id_i, id_j = repo_ids[i], repo_ids[j]
                repo_i, repo_j = repos_map[id_i], repos_map[id_j]

                # Decide which is duplicate (the one with later pushes/creation, or just compare IDs to be deterministic)
                time_i = repo_i.pushed_at or repo_i.created_at or datetime.min
                time_j = repo_j.pushed_at or repo_j.created_at or datetime.min

                if time_i <= time_j:
                    original_id, dup_id = id_i, id_j
                    original_name, dup_name = repo_i.full_name, repo_j.full_name
                else:
                    original_id, dup_id = id_j, id_i
                    original_name, dup_name = repo_j.full_name, repo_i.full_name

                if dup_id not in marked_duplicates:
                    marked_duplicates.add(dup_id)
                    analytics_map[dup_id].duplicate_of_repo_id = original_id
                    analytics_map[dup_id].duplicate_similarity = sim
                    duplicates_detected.append({
                        "duplicate_repo": dup_name,
                        "original_repo": original_name,
                        "similarity": sim
                    })

    # 4. Clustering via KMeans
    # Dynamic cluster count
    k = min(5, max(2, n // 4))
    kmeans = KMeans(n_clusters=k, random_state=42, n_init="auto")
    cluster_indices = kmeans.fit_predict(embeddings_arr)

    # Group repos by cluster index
    clusters_repos = {c: [] for c in range(k)}
    for idx, cluster_idx in enumerate(cluster_indices):
        repo_id = repo_ids[idx]
        clusters_repos[cluster_idx].append(repos_map[repo_id])

    # Assign labels and write to DB
    clusters_summary = []
    for cluster_idx, repo_list in clusters_repos.items():
        label = generate_cluster_label(repo_list, cluster_idx)
        for repo in repo_list:
            analytics_map[repo.id].cluster_label = label
            
        clusters_summary.append({
            "label": label,
            "repositories": [r.full_name for r in repo_list]
        })

    await db.commit()
    logger.info("Successfully ran clustering for user %s. Detected %d duplicates, created %d clusters.", user_id, len(duplicates_detected), k)

    return {
        "status": "success",
        "clusters": clusters_summary,
        "duplicates": duplicates_detected
    }
