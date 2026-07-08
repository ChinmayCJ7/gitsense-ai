import json
import logging
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm

logger = logging.getLogger(__name__)

class PortfolioState(TypedDict):
    context: dict
    assessment: str
    strengths: List[str]
    gaps: List[str]
    suggestions: List[str]
    project_highlights: List[str]

def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()

async def evaluate_competency(state: PortfolioState) -> dict:
    """Evaluate overall competency and compile primary developer strengths."""
    context = state["context"]
    prompt = f"""
Evaluate this software engineering portfolio stats context:
{json.dumps(context, indent=2)}

Act as a Senior Technical Recruiter. Provide a professional, encouraging assessment.
Identify key technical strengths.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "assessment": "High-level summary of their engineering competency, language focus, and project depth",
  "strengths": ["Key strength 1 (e.g. good diversity of tech stack, strong activity)", "Key strength 2"]
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "assessment": data.get("assessment", ""),
            "strengths": data.get("strengths", [])
        }
    except Exception as e:
        logger.error("Portfolio Agent evaluate_competency node failed: %s", str(e))
        return {
            "assessment": "Your portfolio shows solid foundational code. Continue building and documenting.",
            "strengths": ["Diverse programming language usage"]
        }

async def identify_gaps(state: PortfolioState) -> dict:
    """Identify project gaps and compile actionable suggestions and project highlights."""
    context = state["context"]
    prompt = f"""
Evaluate this software engineering portfolio stats context:
{json.dumps(context, indent=2)}

Also consider our preliminary assessment:
- Assessment: {state.get('assessment')}
- Strengths: {state.get('strengths')}

Act as a Technical Director. Identify engineering/best-practice gaps and compile actionable advice + top highlights.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "gaps": ["Key gap 1 (e.g. lack of testing, weak descriptions, no CI pipelines)", "Key gap 2"],
  "suggestions": ["Actionable improvement suggestion 1", "Actionable suggestion 2"],
  "project_highlights": ["Highlight for project X (e.g. high code health, star count)", "Highlight for project Y"]
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "gaps": data.get("gaps", []),
            "suggestions": data.get("suggestions", []),
            "project_highlights": data.get("project_highlights", [])
        }
    except Exception as e:
        logger.error("Portfolio Agent identify_gaps node failed: %s", str(e))
        return {
            "gaps": ["Need more complete documentation or unit testing"],
            "suggestions": ["Run Repository Doctor scans on individual projects for detailed suggestions"],
            "project_highlights": []
        }

# Define and compile StateGraph
workflow = StateGraph(PortfolioState)
workflow.add_node("evaluate_competency", evaluate_competency)
workflow.add_node("identify_gaps", identify_gaps)

workflow.add_edge(START, "evaluate_competency")
workflow.add_edge("evaluate_competency", "identify_gaps")
workflow.add_edge("identify_gaps", END)

portfolio_graph = workflow.compile()
