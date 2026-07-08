import logging
from typing import Any, List, Optional
import httpx

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage, ChatMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from pydantic import Field

from app.core.config import settings

logger = logging.getLogger(__name__)


class ChatGitSense(BaseChatModel):
    """
    Lightweight, dependency-free LangChain-compatible ChatModel.
    Swaps seamlessly between Ollama and OpenAI-compatible endpoints (OpenAI, Gemini, LiteLLM).
    """
    provider: str = Field(default="ollama")
    model_name: str = Field(default="llama3.1")
    api_base: Optional[str] = Field(default=None)
    api_key: Optional[str] = Field(default=None)

    def _format_messages(self, messages: List[BaseMessage]) -> List[dict]:
        formatted = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                role = "system"
            elif isinstance(msg, AIMessage):
                role = "assistant"
            elif isinstance(msg, HumanMessage):
                role = "user"
            elif isinstance(msg, ChatMessage):
                role = msg.role
            else:
                role = "user"
            formatted.append({"role": role, "content": msg.content})
        return formatted

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Synchronous chat completions generation via httpx.Client."""
        formatted = self._format_messages(messages)
        text_response = ""
        timeout = httpx.Timeout(120.0, connect=10.0)

        with httpx.Client(timeout=timeout) as client:
            if self.provider == "ollama":
                url = f"{self.api_base or 'http://localhost:11434'}/api/chat"
                payload = {
                    "model": self.model_name,
                    "messages": formatted,
                    "stream": False
                }
                try:
                    resp = client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    text_response = data.get("message", {}).get("content", "")
                except Exception as e:
                    logger.error("Ollama API request failed: %s", str(e))
                    text_response = f"Error: Failed to contact Ollama LLM at {url}. Detail: {str(e)}"

            else:
                if self.provider == "gemini" and not self.api_base:
                    url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
                else:
                    base = self.api_base or "https://api.openai.com/v1"
                    url = f"{base.rstrip('/')}/chat/completions"

                headers = {}
                api_key = self.api_key or settings.AI_API_KEY
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"

                payload = {
                    "model": self.model_name,
                    "messages": formatted
                }
                if "temperature" in kwargs:
                    payload["temperature"] = kwargs["temperature"]

                try:
                    resp = client.post(url, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    text_response = data["choices"][0]["message"]["content"]
                except Exception as e:
                    logger.error("OpenAI-compatible LLM request failed: %s", str(e))
                    text_response = f"Error: Failed to communicate with LLM provider '{self.provider}'. Detail: {str(e)}"

        ai_msg = AIMessage(content=text_response)
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])

    async def _agenerate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Asynchronous chat completions generation via httpx."""
        formatted = self._format_messages(messages)
        text_response = ""

        # Timeout configuration
        timeout = httpx.Timeout(120.0, connect=10.0)

        async with httpx.AsyncClient(timeout=timeout) as client:
            if self.provider == "ollama":
                url = f"{self.api_base or 'http://localhost:11434'}/api/chat"
                payload = {
                    "model": self.model_name,
                    "messages": formatted,
                    "stream": False
                }
                try:
                    resp = await client.post(url, json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                    text_response = data.get("message", {}).get("content", "")
                except Exception as e:
                    logger.error("Ollama API request failed: %s", str(e))
                    text_response = f"Error: Failed to contact Ollama LLM at {url}. Detail: {str(e)}"

            else:
                # OpenAI, Gemini, or LiteLLM endpoints
                # For Gemini, if provider is 'gemini' and api_base is not set, use Google OpenAI compatibility URL
                if self.provider == "gemini" and not self.api_base:
                    # Google Gemini OpenAI compatibility endpoint
                    url = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
                else:
                    base = self.api_base or "https://api.openai.com/v1"
                    url = f"{base.rstrip('/')}/chat/completions"

                headers = {}
                api_key = self.api_key or settings.AI_API_KEY
                
                # Gemini expects key as header 'api-key' or query parameter, but in OpenAI compatibility mode,
                # standard 'Authorization: Bearer <key>' works.
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"

                payload = {
                    "model": self.model_name,
                    "messages": formatted
                }
                
                # Apply optional kwargs like temperature
                if "temperature" in kwargs:
                    payload["temperature"] = kwargs["temperature"]

                try:
                    resp = await client.post(url, json=payload, headers=headers)
                    resp.raise_for_status()
                    data = resp.json()
                    text_response = data["choices"][0]["message"]["content"]
                except Exception as e:
                    logger.error("OpenAI-compatible LLM request failed: %s", str(e))
                    text_response = f"Error: Failed to communicate with LLM provider '{self.provider}'. Detail: {str(e)}"

        ai_msg = AIMessage(content=text_response)
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])

    @property
    def _llm_type(self) -> str:
        return "gitsense_chat"


def get_llm() -> ChatGitSense:
    """Factory to return initialized custom ChatModel based on application settings."""
    return ChatGitSense(
        provider=settings.AI_PROVIDER,
        model_name=settings.AI_MODEL_NAME,
        api_base=settings.AI_API_BASE,
        api_key=settings.AI_API_KEY
    )
