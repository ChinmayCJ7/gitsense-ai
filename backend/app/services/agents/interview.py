import json
import logging
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm

logger = logging.getLogger(__name__)

class InterviewState(TypedDict):
    repo_name: str
    language: str
    last_question: str
    candidate_answer: str
    is_finished: bool
    score: int
    feedback: str
    next_question: str
    final_summary: str

def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()

async def grade_candidate_answer(state: InterviewState) -> dict:
    """Evaluate candidate answer to generate constructive feedback and score (1-10)."""
    prompt = f"""
You are a Lead Software Architect conducting a technical interview.
Candidate Project: {state['repo_name']} ({state['language']})
Question asked: "{state['last_question']}"
Candidate's response: "{state['candidate_answer']}"

Evaluate the candidate's response. Grade it on a scale from 1 to 10 (as an integer).
Provide brief, constructive feedback on their answer. Detail strengths and gaps in their knowledge.
Return ONLY a valid JSON object matching the schema below. Do not output any markdown wrappers.

JSON Schema:
{{
  "feedback": "Constructive feedback on their answer.",
  "score": 8
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "feedback": data.get("feedback", "Good answer."),
            "score": int(data.get("score", 7))
        }
    except Exception as e:
        logger.error("Interview Agent grade_candidate_answer node failed: %s", str(e))
        return {
            "feedback": "Thanks for your response. That covers the basic implementation details.",
            "score": 7
        }

async def generate_interview_next_step(state: InterviewState) -> dict:
    """Progress the interview session by posing a follow-up or compiling the final hiring recommendation."""
    is_finished = state["is_finished"]
    
    prompt = f"""
You are a Lead Software Architect conducting a technical interview.
Candidate Project: {state['repo_name']} ({state['language']})
Question asked: "{state['last_question']}"
Candidate's response: "{state['candidate_answer']}"
Feedback given: "{state.get('feedback', '')}"
Current score: {state.get('score', 7)}

Based on whether the interview is finished ('is_finished' is {str(is_finished).lower()}):
- If is_finished is TRUE: Generate a final summary of their performance, an overall hiring verdict, and recommendations.
- If is_finished is FALSE: Ask a challenging follow-up technical interview question.

Return ONLY a valid JSON object matching the schema below. Do not output any markdown wrappers.

JSON Schema:
{{
  "next_question": "Next interview question here (leave empty if is_finished is true)",
  "final_summary": "Overall interview recap and hiring verdict (leave empty if is_finished is false)"
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "next_question": data.get("next_question", "") if not is_finished else "",
            "final_summary": data.get("final_summary", "") if is_finished else ""
        }
    except Exception as e:
        logger.error("Interview Agent generate_interview_next_step node failed: %s", str(e))
        if is_finished:
            return {"next_question": "", "final_summary": "Interview completed successfully."}
        else:
            return {"next_question": "Can you explain how you handle configuration and environment variables?", "final_summary": ""}

# Define and compile StateGraph
workflow = StateGraph(InterviewState)
workflow.add_node("grade_candidate_answer", grade_candidate_answer)
workflow.add_node("generate_interview_next_step", generate_interview_next_step)

workflow.add_edge(START, "grade_candidate_answer")
workflow.add_edge("grade_candidate_answer", "generate_interview_next_step")
workflow.add_edge("generate_interview_next_step", END)

interview_graph = workflow.compile()
