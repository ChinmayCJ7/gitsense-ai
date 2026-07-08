import json
import logging
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm

logger = logging.getLogger(__name__)

class DoctorState(TypedDict):
    context: dict
    purpose: str
    strengths_json: List[str]
    weaknesses_json: List[str]
    missing_json: List[str]
    maturity_level: str
    architecture_review: str
    suggested_roadmap_json: List[str]
    resume_value_score: int

def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()

async def analyze_general(state: DoctorState) -> dict:
    """Analyze repo metadata to determine purpose, strengths, weaknesses, and maturity level."""
    context = state["context"]
    prompt = f"""
Analyze this GitHub repository metadata and diagnostics data:
{json.dumps(context, indent=2)}

You are an expert Senior Software Engineer.
Determine the project's purpose, key strengths, primary weaknesses, missing best practices (like tests, CI, README), and overall maturity level.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "purpose": "A concise summary of what this repository/project does",
  "strengths_json": ["Strength 1", "Strength 2"],
  "weaknesses_json": ["Weakness 1", "Weakness 2"],
  "missing_json": ["Missing item 1 (e.g. LICENSE, CI/CD pipeline)"],
  "maturity_level": "One word: 'Prototype', 'Experimental', 'Developing', or 'Mature'"
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "purpose": data.get("purpose", ""),
            "strengths_json": data.get("strengths_json", []),
            "weaknesses_json": data.get("weaknesses_json", []),
            "missing_json": data.get("missing_json", []),
            "maturity_level": data.get("maturity_level", "Developing")
        }
    except Exception as e:
        logger.error("Doctor Agent general analysis node failed: %s", str(e))
        return {
            "purpose": f"A repository named {context.get('name')} written in {context.get('primary_language')}.",
            "strengths_json": ["Primary language: " + str(context.get("primary_language"))],
            "weaknesses_json": ["Requires deeper evaluation"],
            "missing_json": [],
            "maturity_level": "Developing"
        }

async def review_architecture(state: DoctorState) -> dict:
    """Analyze architecture structure, compile roadmap, and calculate resume value score."""
    context = state["context"]
    prompt = f"""
Analyze the architecture, technologies, and layout of this repository:
{json.dumps(context, indent=2)}

Also consider our general analysis findings:
- Purpose: {state.get('purpose')}
- Strengths: {state.get('strengths_json')}
- Weaknesses: {state.get('weaknesses_json')}
- Missing: {state.get('missing_json')}
- Maturity: {state.get('maturity_level')}

You are an expert Software Architect and Tech Recruiter.
Evaluate the code structure, technology choices, scale capabilities, and overall value on a candidate's resume (0-100 score).
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "architecture_review": "Technical assessment of project layout, dependencies, technologies, and scalability",
  "suggested_roadmap_json": ["Roadmap item 1 (next concrete coding steps)", "Roadmap item 2"],
  "resume_value_score": 85
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "architecture_review": data.get("architecture_review", ""),
            "suggested_roadmap_json": data.get("suggested_roadmap_json", []),
            "resume_value_score": int(data.get("resume_value_score", 50))
        }
    except Exception as e:
        logger.error("Doctor Agent architecture review node failed: %s", str(e))
        return {
            "architecture_review": "Structure review complete.",
            "suggested_roadmap_json": ["Add comprehensive unit tests", "Improve documentation in README"],
            "resume_value_score": 50
        }

# Define and compile the StateGraph
workflow = StateGraph(DoctorState)
workflow.add_node("analyze_general", analyze_general)
workflow.add_node("review_architecture", review_architecture)

workflow.add_edge(START, "analyze_general")
workflow.add_edge("analyze_general", "review_architecture")
workflow.add_edge("review_architecture", END)

doctor_graph = workflow.compile()
