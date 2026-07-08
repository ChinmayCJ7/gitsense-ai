# Roadmap

## ✅ Built (Phase 1)
- System architecture, clean-architecture backend folder structure
- Full normalized DB schema (11 tables) + ER diagram + Alembic setup
- GitHub OAuth login flow (authorize → callback → JWT issuance)
- Token encryption at rest (Fernet)
- Dashboard summary API (repo counts, stars/forks/issues, top languages) + working
  React dashboard page with charts
- Repository list API with filtering/pagination
- Repository Health Score engine (deterministic, weighted, unit-testable) — the
  quantitative backbone the AI-based features below will build on
- Docker Compose local dev, Dockerfile, GitHub Actions CI (lint + security scan + tests)

## ✅ Built (Phase 2)
- `services/github_sync.py`: pull repos/commits/languages/contributors, upsert into DB,
  respect GitHub rate limits, log to `SyncHistory`
- APScheduler background job for optional auto-sync
- Empty Repository Detector (rule-based: file count, README-only, no commits)

## ✅ Built (Phase 3)
- Wire `bandit`, `semgrep`, `detect-secrets`, `pip-audit` into a background scan job
  that clones each repo shallow (GitPython), runs the toolchain, writes `SecurityReport`
- Risk-level aggregation (low/medium/high/critical) feeding into health score

## ✅ Built (Phase 4)
- `sentence-transformers` embeddings over README + repo metadata
- Cosine similarity for duplicate detection; `scikit-learn` KMeans/HDBSCAN for clustering
- Persist embeddings + cluster labels on `RepositoryAnalytics`

## 🔜 Phase 5 — AI features (LangGraph agents)
- Repository Doctor (per-repo AI report)
- Portfolio Analyzer (aggregate score + suggestions)
- GitHub Wrapped (yearly summary + shareable cards)
- AI Chat Assistant (RAG over the user's own repo data)
- AI Resume Generator (PDF export)
- AI Interview Assistant

## 🔜 Phase 6 — Polish
- Command palette, onboarding flow, toast notifications, loading skeletons everywhere
- React Flow-based repository relationship/cluster visualization
- Full pytest coverage + Playwright e2e for critical flows
