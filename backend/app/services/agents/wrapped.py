import json
import logging
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm

logger = logging.getLogger(__name__)

class WrappedState(TypedDict):
    context: dict
    persona: str
    summary_message: str

def clean_json_markdown(llm_output: str) -> str:
    s = llm_output.strip()
    if s.startswith("```json"):
        s = s[7:]
    elif s.startswith("```"):
        s = s[3:]
    if s.endswith("```"):
        s = s[:-3]
    return s.strip()

async def generate_persona(state: WrappedState) -> dict:
    """Analyze stats to generate a unique, quirky coder persona."""
    context = state["context"]
    prompt = f"""
Act as a fun, creative Git wrapped narrator. Analyze this developer's coding statistics:
{json.dumps(context, indent=2)}

Generate a unique, quirky coder persona title (e.g. 'Late Night Code Sorcerer', 'Bug Crusher Supreme', 'Elegant Documenter', 'Weekend Warrior').
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "persona": "Persona Title Here"
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "persona": data.get("persona", "Code Architect")
        }
    except Exception as e:
        logger.error("Wrapped Agent generate_persona node failed: %s", str(e))
        return {
            "persona": "Code Architect"
        }

async def generate_summary(state: WrappedState) -> dict:
    """Generate a fun, personalized yearly recap narrative based on statistics and persona."""
    context = state["context"]
    prompt = f"""
Act as a fun, creative Git wrapped narrator.
Review this developer's coding statistics:
{json.dumps(context, indent=2)}

Also consider their assigned persona: '{state.get('persona')}'

Generate a fun, personalized 2-sentence summary message wrapping up their year.
Return ONLY a valid JSON object matching this schema. Do not output any markdown wrappers.

JSON Schema:
{{
  "summary_message": "Recap message here."
}}
"""
    llm = get_llm()
    try:
        response = await llm.ainvoke(prompt)
        cleaned = clean_json_markdown(response.content)
        data = json.loads(cleaned)
        return {
            "summary_message": data.get("summary_message", "")
        }
    except Exception as e:
        logger.error("Wrapped Agent generate_summary node failed: %s", str(e))
        return {
            "summary_message": f"In {context.get('year')}, you pushed {context.get('total_commits')} commits, with {context.get('top_month')} being your peak month. Keep up the clean building!"
        }

# Define and compile StateGraph
workflow = StateGraph(WrappedState)
workflow.add_node("generate_persona", generate_persona)
workflow.add_node("generate_summary", generate_summary)

workflow.add_edge(START, "generate_persona")
workflow.add_edge("generate_persona", "generate_summary")
workflow.add_edge("generate_summary", END)

wrapped_graph = workflow.compile()
