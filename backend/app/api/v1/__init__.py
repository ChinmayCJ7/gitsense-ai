from fastapi import APIRouter

from app.api.v1 import auth, dashboard, repositories, security, clustering, ai_reports, wrapped, chat, interview

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(repositories.router)
api_router.include_router(security.router)
api_router.include_router(clustering.router)
api_router.include_router(ai_reports.router)
api_router.include_router(wrapped.router)
api_router.include_router(chat.router)
api_router.include_router(interview.router)
