import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from langchain_core.messages import AIMessage, HumanMessage
from app.services.agents import (
    doctor_graph,
    portfolio_graph,
    wrapped_graph,
    chat_graph,
    resume_graph,
    interview_graph,
)

@pytest.mark.asyncio
@patch("app.services.agents.doctor.get_llm")
async def test_doctor_graph(mock_get_llm):
    # Setup mock LLM response
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    # Configure different mock outputs for the two node calls
    mock_llm.ainvoke.side_effect = [
        AIMessage(content="""
        {
          "purpose": "Test Repo Doctor Purpose",
          "strengths_json": ["Strength 1", "Strength 2"],
          "weaknesses_json": ["Weakness 1"],
          "missing_json": ["Missing README"],
          "maturity_level": "Prototype"
        }
        """),
        AIMessage(content="""
        {
          "architecture_review": "Clean backend design",
          "suggested_roadmap_json": ["Task 1", "Task 2"],
          "resume_value_score": 85
        }
        """)
    ]

    context = {"name": "test-repo", "primary_language": "Python"}
    result = await doctor_graph.ainvoke({"context": context})

    assert result["purpose"] == "Test Repo Doctor Purpose"
    assert result["strengths_json"] == ["Strength 1", "Strength 2"]
    assert result["weaknesses_json"] == ["Weakness 1"]
    assert result["missing_json"] == ["Missing README"]
    assert result["maturity_level"] == "Prototype"
    assert result["architecture_review"] == "Clean backend design"
    assert result["suggested_roadmap_json"] == ["Task 1", "Task 2"]
    assert result["resume_value_score"] == 85

@pytest.mark.asyncio
@patch("app.services.agents.portfolio.get_llm")
async def test_portfolio_graph(mock_get_llm):
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    mock_llm.ainvoke.side_effect = [
        AIMessage(content="""
        {
          "assessment": "Strong technical portfolio.",
          "strengths": ["Active contribution", "Testing focus"]
        }
        """),
        AIMessage(content="""
        {
          "gaps": ["Missing CI config"],
          "suggestions": ["Add Github Actions"],
          "project_highlights": ["Project X: 100 stars"]
        }
        """)
    ]

    context = {"total_projects": 5}
    result = await portfolio_graph.ainvoke({"context": context})

    assert result["assessment"] == "Strong technical portfolio."
    assert result["strengths"] == ["Active contribution", "Testing focus"]
    assert result["gaps"] == ["Missing CI config"]
    assert result["suggestions"] == ["Add Github Actions"]
    assert result["project_highlights"] == ["Project X: 100 stars"]

@pytest.mark.asyncio
@patch("app.services.agents.wrapped.get_llm")
async def test_wrapped_graph(mock_get_llm):
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    mock_llm.ainvoke.side_effect = [
        AIMessage(content='{"persona": "Weekend Warrior"}'),
        AIMessage(content='{"summary_message": "Awesome contributions this year!"}')
    ]

    context = {"year": 2026, "total_commits": 120}
    result = await wrapped_graph.ainvoke({"context": context})

    assert result["persona"] == "Weekend Warrior"
    assert result["summary_message"] == "Awesome contributions this year!"

@pytest.mark.asyncio
@patch("app.services.agents.chat.get_llm")
async def test_chat_graph(mock_get_llm):
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    mock_llm.ainvoke.return_value = AIMessage(content="Here is some info about your repo.")

    context = [{"name": "repo-1"}]
    messages = [HumanMessage(content="Tell me about my repo")]
    result = await chat_graph.ainvoke({"messages": messages, "context": context})

    assert result["response"] == "Here is some info about your repo."

@pytest.mark.asyncio
@patch("app.services.agents.resume.get_llm")
async def test_resume_graph(mock_get_llm):
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    mock_llm.ainvoke.side_effect = [
        AIMessage(content='{"summary": "Experienced python developer."}'),
        AIMessage(content='{"projects": {"repo-1": ["Designed backend service.", "Managed databases."]}}')
    ]

    result = await resume_graph.ainvoke({
        "skills": ["Python"],
        "repos": [{"name": "repo-1", "language": "Python"}]
    })

    assert result["summary"] == "Experienced python developer."
    assert result["projects"] == {"repo-1": ["Designed backend service.", "Managed databases."]}

@pytest.mark.asyncio
@patch("app.services.agents.interview.get_llm")
async def test_interview_graph(mock_get_llm):
    mock_llm = MagicMock()
    mock_llm.ainvoke = AsyncMock()
    mock_get_llm.return_value = mock_llm

    mock_llm.ainvoke.side_effect = [
        AIMessage(content='{"feedback": "Excellent response.", "score": 9}'),
        AIMessage(content='{"next_question": "How do you scale databases?", "final_summary": ""}')
    ]

    result = await interview_graph.ainvoke({
        "repo_name": "gitsense-ai",
        "language": "Python",
        "last_question": "Explain your database setup",
        "candidate_answer": "I used SQLAlchemy with AsyncPG",
        "is_finished": False
    })

    assert result["feedback"] == "Excellent response."
    assert result["score"] == 9
    assert result["next_question"] == "How do you scale databases?"
    assert result["final_summary"] == ""
