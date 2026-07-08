# GitSense AI

AI-powered GitHub intelligence platform — analyze, organize, secure, and improve
your GitHub repositories. Think **GitHub + Spotify Wrapped + AI Code Reviewer +
Portfolio Analyzer + Security Scanner**, built entirely on free infrastructure.

> **Status:** Phase 1 scaffold. Auth, dashboard summary, repository listing, and the
> health-score engine are wired end-to-end. Everything else in the full spec
> (Security Center, Repository Doctor, Portfolio Analyzer, GitHub Wrapped, AI Chat,
> Resume Generator, clustering/duplicate detection) is modeled in the DB schema and
> stubbed as routes, ready to be built out feature-by-feature. See [ROADMAP.md](./ROADMAP.md).

## Architecture

```
┌─────────────┐      ┌──────────────────┐      ┌─────────────────┐
│   Frontend   │◄────►│      Backend      │◄────►│  Supabase (PG)   │
│ React+Vite  │ REST │  FastAPI (async)  │      │ + Storage        │
│  Vercel      │      │  Render / Koyeb   │      │                  │
└─────────────┘      └────────┬─────────┘      └─────────────────┘
                                │
                     ┌──────────┴──────────┐
                     │   Background jobs    │
                     │  APScheduler + AI    │
                     │  (LangGraph/LiteLLM)  │
                     └──────────────────────┘
```

**Backend — Clean Architecture layers**

```
backend/app/
├── api/          # FastAPI routers (HTTP layer only, no business logic)
│   └── v1/
├── core/         # config, database session, cross-cutting concerns
├── models/       # SQLAlchemy ORM models (see docs/DATABASE.md for ER diagram)
├── schemas/      # Pydantic request/response contracts
├── services/      # business logic (health score, GitHub sync, AI reports...)
├── repositories/ # DB query layer (kept separate from services for testability)
├── security/     # JWT, encryption, OAuth
├── background/   # APScheduler jobs (scheduled sync, re-scoring)
└── utils/
```

Why this split: `api/` never talks to the DB directly — it calls `services/`, which
calls `repositories/` for data access. This keeps route handlers thin and lets you
unit-test scoring/security logic without spinning up FastAPI at all.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind, shadcn/ui, TanStack Query, Zustand, Framer Motion, Recharts, React Flow |
| Backend | FastAPI, SQLAlchemy 2.0 (async), Alembic, Pydantic v2, APScheduler |
| DB | PostgreSQL via Supabase (free tier) |
| AI | LangGraph + LangChain + LiteLLM — swap between Ollama (local, free), OpenAI-compatible, or Gemini via `AI_PROVIDER` env var |
| Static/security analysis | ruff, pylint, bandit, semgrep, detect-secrets, truffleHog, pip-audit, radon |
| Deployment | Vercel (frontend) · Render/Koyeb (backend) · Supabase (DB + storage) · Upstash (Redis, optional) — **no AWS, no paid tiers required** |

## Local development

```bash
cp backend/.env.example backend/.env   # fill in GITHUB_CLIENT_ID/SECRET, JWT_SECRET_KEY
docker compose up --build
```

- Backend: http://localhost:8000/api/docs
- Frontend: http://localhost:5173

### GitHub OAuth app setup
Create an OAuth App at github.com/settings/developers with:
- Homepage URL: `http://localhost:5173`
- Authorization callback URL: `http://localhost:8000/api/v1/auth/github/callback`

## Deployment (all free tier)

1. **Supabase**: create a project → copy the Postgres connection string into `DATABASE_URL`.
2. **Backend (Render or Koyeb)**: deploy `backend/` as a Docker web service, set env vars
   from `.env.example`, run `alembic upgrade head` as a release/build command.
3. **Frontend (Vercel)**: import `frontend/`, set the API proxy/base URL to your deployed
   backend URL.
4. **GitHub OAuth app**: update callback URL to your production backend URL.
5. **Upstash Redis** (optional, for caching sync jobs): create a free database, set `REDIS_URL`.

## Testing

```bash
cd backend && pytest --cov=app
```

Health-score logic in `app/services/health_score.py` is pure/deterministic and is the
place to start for unit tests — no DB or network needed.

## Docs

- [`docs/DATABASE.md`](./docs/DATABASE.md) — full ER diagram + schema rationale
- [`ROADMAP.md`](./ROADMAP.md) — what's built vs. what's next, in build order
