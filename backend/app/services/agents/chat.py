import logging
from typing import TypedDict, List
from langgraph.graph import StateGraph, START, END
from app.core.ai import get_llm
from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage, AIMessage

logger = logging.getLogger(__name__)

class ChatState(TypedDict):
    messages: List[BaseMessage]
    context: List[dict]
    response: str

async def retrieve_context(state: ChatState) -> dict:
    """Retrieve/filter relevant repository context based on the user query."""
    # In a full-blown RAG, we would use embeddings to query vector store.
    # Here, we have the complete user repository list. We will pass it
    # to the next node. If the query references specific repositories,
    # we can prioritize them.
    # Simply forwarding context in state is standard.
    return {"context": state.get("context", [])}

async def generate_response(state: ChatState) -> dict:
    """Call LLM with conversation history and repository context."""
    messages = state["messages"]
    context = state["context"]
    
    # Extract the user's latest query
    user_query = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            user_query = msg.content
            break
            
    system_prompt = f"""
You are the GitSense AI Assistant, an elite senior engineering consultant.
The user is asking questions about their coding portfolio and repositories.
Here is the complete context of all repositories owned by the user:

Repositories context:
{context}

Rules:
- Be highly specific, referencing their actual repository names.
- Provide concrete, actionable advice based on code health scores and security findings.
- Keep answers concise, developer-friendly, and professional.
"""
    llm = get_llm()
    try:
        chat_history = [SystemMessage(content=system_prompt)] + messages
        response = await llm.ainvoke(chat_history)
        return {"response": response.content.strip()}
    except Exception as e:
        logger.error("Chat Agent response node failed: %s", str(e))
        return {"response": f"Error: GitSense AI model was unable to process your request. Detail: {str(e)}"}

# Define and compile StateGraph
workflow = StateGraph(ChatState)
workflow.add_node("retrieve_context", retrieve_context)
workflow.add_node("generate_response", generate_response)

workflow.add_edge(START, "retrieve_context")
workflow.add_edge("retrieve_context", "generate_response")
workflow.add_edge("generate_response", END)

chat_graph = workflow.compile()
