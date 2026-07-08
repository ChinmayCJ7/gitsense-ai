from datetime import datetime, UTC
import logging
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.ai import get_llm
from app.models.models import User, Repository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/interview", tags=["AI Interview Assistant"])

# Ephemeral in-memory interview session mapping
# In production, this can be stored in Redis or database table
INTERVIEW_SESSIONS = {}


class InterviewStartIn(BaseModel):
    repository_id: str


class InterviewRespondIn(BaseModel):
    answer: str


def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()


@router.post("/start")
async def start_interview_session(
    payload: InterviewStartIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Start a mock technical interview session based on a specific repository.
    Generates the initial greeting and question.
    """
    repo = await db.get(Repository, payload.repository_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found.")

    # Formulate initial question
    prompt = f"""
You are a Lead Software Architect interviewing a candidate for a role.
The candidate listed this project on their resume:
Project: {repo.name}
Description: {repo.description or "A software project"}
Primary Language: {repo.primary_language or "Code"}
Topics: {', '.join(repo.topics) if repo.topics else 'None'}

Greet the candidate warmly. Ask them one specific, challenging technical interview question
about how they would build, optimize, or scale a system like {repo.name} using {repo.primary_language or 'their languages'}.

Return ONLY the plain text interviewer message. Do not add JSON or codeblock styling.
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        initial_question = response.content.strip()
    except Exception as e:
        logger.error("Failed to generate interview start question: %s", str(e))
        initial_question = f"Welcome! Let's talk about your project '{repo.name}'. Can you explain the overall system architecture and why you chose {repo.primary_language or 'this language'}?"

    # Store state
    INTERVIEW_SESSIONS[user.id] = {
        "repository_id": repo.id,
        "repo_name": repo.name,
        "language": repo.primary_language or "Code",
        "history": [
            {"role": "interviewer", "content": initial_question}
        ],
        "question_count": 1,
        "total_score": 0
    }

    return {
        "status": "interview_started",
        "repo_name": repo.name,
        "question": initial_question
    }


@router.post("/respond")
async def respond_to_interview_question(
    payload: InterviewRespondIn,
    user: User = Depends(get_current_user),
):
    """
    Submit a candidate response.
    Returns feedback, a score for the answer, and the next question (or wrap-up).
    """
    session = INTERVIEW_SESSIONS.get(user.id)
    if not session:
        raise HTTPException(status_code=400, detail="No active interview session found. Call /start first.")

    last_question = session["history"][-1]["content"]
    session["history"].append({"role": "candidate", "content": payload.answer})

    q_count = session["question_count"]
    is_finished = q_count >= 3

    # LLM Prompt for feedback
    prompt = f"""
You are a Lead Software Architect conducting a technical interview.
Candidate Project: {session['repo_name']} ({session['language']})
Question asked: "{last_question}"
Candidate's response: "{payload.answer}"

Evaluate the candidate's response.
Return ONLY a valid JSON object matching the schema below.

If 'is_finished' is true (this is the final wrap-up), summarize their performance, calculate their average score, and give final hiring recommendations.
If 'is_finished' is false, generate a challenging next follow-up question.

JSON Schema:
{{
  "feedback": "Constructive feedback on their answer. Detail strengths and points they could have mentioned.",
  "score": 8, // Integer score from 1-10 for this answer
  "next_question": "Next interview question here (empty if is_finished is true)",
  "is_finished": {str(is_finished).lower()},
  "final_summary": "Overall interview recap and verdict (empty if is_finished is false)"
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        content_cleaned = clean_json_markdown(response.content)
        data = json.loads(content_cleaned)
    except Exception as e:
        logger.error("Failed to parse interview response: %s", str(e))
        data = {
            "feedback": "Thanks for your response. That covers the basic implementation details.",
            "score": 7,
            "next_question": "Let's move on. How do you handle error handling and reliability in this project?",
            "is_finished": is_finished,
            "final_summary": "Interview completed."
        }

    # Update session
    score = int(data.get("score", 7))
    session["total_score"] += score
    session["question_count"] += 1

    if data.get("is_finished"):
        # Wrap up and clear session
        final_verdict = {
            "is_finished": True,
            "feedback": data.get("feedback"),
            "score": score,
            "final_summary": data.get("final_summary") or f"Mock interview completed. Total score: {session['total_score']}/30.",
            "repo_name": session["repo_name"]
        }
        INTERVIEW_SESSIONS.pop(user.id, None)
        return final_verdict
    else:
        # Append next question
        next_q = data.get("next_question", "Can you explain how you handle configuration and environment variables?")
        session["history"].append({"role": "interviewer", "content": next_q})
        return {
            "is_finished": False,
            "feedback": data.get("feedback"),
            "score": score,
            "next_question": next_q
        }
