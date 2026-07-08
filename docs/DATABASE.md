# GitSense AI — Database Design

## ER Diagram

```mermaid
erDiagram
    USERS ||--o| GITHUB_ACCOUNTS : "has one"
    USERS ||--o| USER_SETTINGS : "has one"
    USERS ||--o{ REPOSITORIES : "owns many"
    USERS ||--o{ SYNC_HISTORY : "triggers many"

    REPOSITORIES ||--o{ REPOSITORY_LANGUAGES : "has many"
    LANGUAGES ||--o{ REPOSITORY_LANGUAGES : "used in many"
    REPOSITORIES ||--o{ COMMITS : "has many"
    REPOSITORIES ||--o| REPOSITORY_ANALYTICS : "has one"
    REPOSITORIES ||--o| SECURITY_REPORTS : "has one"
    REPOSITORIES ||--o| AI_REPORTS : "has one"
    REPOSITORIES ||--o| REPOSITORY_SCORES : "has one"
    REPOSITORIES }o--o| REPOSITORIES : "duplicate_of (self-ref)"

    USERS {
        uuid id PK
        string email
        string hashed_password
        string full_name
        bool is_active
    }
    GITHUB_ACCOUNTS {
        uuid id PK
        uuid user_id FK
        int github_id
        string username
        text access_token_encrypted
    }
    REPOSITORIES {
        uuid id PK
        uuid owner_id FK
        int github_repo_id
        string name
        bool is_private
        bool is_archived
        int stars
        int forks
        string primary_language
    }
    LANGUAGES {
        uuid id PK
        string name
    }
    REPOSITORY_LANGUAGES {
        uuid id PK
        uuid repository_id FK
        uuid language_id FK
        int bytes_count
    }
    COMMITS {
        uuid id PK
        uuid repository_id FK
        string sha
        datetime committed_at
    }
    REPOSITORY_ANALYTICS {
        uuid id PK
        uuid repository_id FK
        bool is_empty
        uuid duplicate_of_repo_id FK
        float duplicate_similarity
        string cluster_label
    }
    SECURITY_REPORTS {
        uuid id PK
        uuid repository_id FK
        string risk_level
        int secrets_found
    }
    AI_REPORTS {
        uuid id PK
        uuid repository_id FK
        text purpose
        int resume_value_score
    }
    REPOSITORY_SCORES {
        uuid id PK
        uuid repository_id FK
        int health_score
        string recommendation
    }
    USER_SETTINGS {
        uuid id PK
        uuid user_id FK
        string theme
        string preferred_ai_provider
    }
    SYNC_HISTORY {
        uuid id PK
        uuid user_id FK
        string status
        int repos_synced
    }
```

## Relationship notes

- **User -> GithubAccount** is 1:1. A user can exist without a GitHub account only
  transiently, during signup — in practice GitHub OAuth is the only login method in v1.
- **Repository -> RepositoryLanguage -> Language** is a classic many-to-many join,
  storing byte counts per language (mirrors GitHub's `/languages` endpoint) so language
  breakdown charts don't need to re-hit the GitHub API.
- **Repository -> RepositoryAnalytics / SecurityReport / AIReport / RepositoryScore**
  are all 1:1 "detail tables" kept separate from `repositories` itself so that:
  - re-running a security scan or AI report doesn't require touching the core repo row,
  - these tables can be regenerated/invalidated independently (different refresh cadences),
  - the core `repositories` table stays lean for fast dashboard queries.
- **RepositoryAnalytics.duplicate_of_repo_id** is a self-referencing FK back onto
  `repositories`, used by the Duplicate Repository Detector.
- **SyncHistory** is an append-only audit log — one row per manual or scheduled sync run,
  so users can see sync status/history and we can debug failed syncs.

## Indexing strategy

- `github_accounts.github_id` — unique index, used on OAuth callback lookup.
- `repositories(owner_id, github_repo_id)` — unique composite index, prevents duplicate
  rows on re-sync and is the primary lookup path for "does this repo already exist".
- `repositories.name`, `commits.sha` — btree indexes for search/filtering.

## Why detail tables instead of one wide `repositories` row

Health score, security findings, and AI reports all have different refresh cadences
(security should re-scan on every sync; AI reports are expensive and cached longer).
Splitting them into their own tables means each background job can update its own
table without locking or rewriting the entire repository row.
