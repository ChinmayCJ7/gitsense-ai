import json
import logging
from typing import TypedDict, List, Dict
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm

logger = logging.getLogger(__name__)

class ResumeState(TypedDict):
    skills: List[str]
    repos: List[dict]
    summary: str
    projects: Dict[str, List[str]]

def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()

async def create_summary(state: ResumeState) -> dict:
    """Generate a highly professional summary from skills and repo context."""
    skills = state["skills"]
    repos = state["repos"]
    
    prompt = f"""
Create a professional resume summary for a software developer.
Technical skills: {', '.join(skills)}
Top repositories metadata: {json.dumps(repos, indent=2)}

Write exactly 2 professional sentences highlighting their developer profile, skill diversity, and accomplishments.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "summary": "Full professional summary text"
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "summary": data.get("summary", "")
        }
    except Exception as e:
        logger.error("Resume Agent create_summary node failed: %s", str(e))
        return {
            "summary": f"Talented software developer active on GitHub. Experienced with {', '.join(skills[:4])}."
        }

async def write_project_experience(state: ResumeState) -> dict:
    """Translate top coding projects into bullet point accomplishments with action verbs."""
    repos = state["repos"]
    prompt = f"""
Translate these coding repositories into highly professional resume project experiences:
{json.dumps(repos, indent=2)}

For each project, write exactly 2 bullet points describing key accomplishments using strong action verbs (e.g. 'Engineered', 'Optimized', 'Integrated', 'Developed').
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "projects": {{
    "project_name_1": ["Bullet point 1", "Bullet point 2"],
    "project_name_2": ["Bullet point 1", "Bullet point 2"]
  }}
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "projects": data.get("projects", {})
        }
    except Exception as e:
        logger.error("Resume Agent write_project_experience node failed: %s", str(e))
        return {
            "projects": {
                r["name"]: [
                    f"Developed project in {r.get('language')} incorporating modular code practices.",
                    f"Maintained codebase version history and configuration."
                ] for r in repos
            }
        }

# Define and compile StateGraph
workflow = StateGraph(ResumeState)
workflow.add_node("create_summary", create_summary)
workflow.add_node("write_project_experience", write_project_experience)

workflow.add_edge(START, "create_summary")
workflow.add_edge("create_summary", "write_project_experience")
workflow.add_edge("write_project_experience", END)

resume_graph = workflow.compile()
