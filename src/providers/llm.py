import logging
from typing import Protocol, TypeVar

from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from src.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    async def structured(self, messages: list[BaseMessage], schema: type[T]) -> T: ...

    async def complete(self, messages: list[BaseMessage]) -> str: ...


def model_chain(primary: str | None = None) -> list[str]:
    """The primary model, then the fallbacks OpenRouter tries in order."""
    chain = [primary or settings.LLM_MODEL]
    for model in settings.llm_fallback_models:
        if model and model not in chain:
            chain.append(model)
    return chain


class OpenRouterLLM:
    def __init__(self, model: str | None = None) -> None:
        chain = model_chain(model)
        # OpenRouter tries each model in `models` in order when one errors, is rate
        # limited or refuses the request. Without fallbacks, send the plain request.
        extra_body = {"models": chain} if len(chain) > 1 else None
        self.model = ChatOpenAI(
            model=chain[0],
            api_key=settings.OPENROUTER_API_KEY,
            base_url=settings.OPENROUTER_BASE_URL,
            temperature=0.1,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=1,
            extra_body=extra_body,
        )

    async def structured(self, messages: list[BaseMessage], schema: type[T]) -> T:
        runnable = self.model.with_structured_output(schema)
        return await runnable.ainvoke(messages)

    async def complete(self, messages: list[BaseMessage]) -> str:
        response = await self.model.ainvoke(messages)
        return str(response.content)


def build_llm(model: str | None = None) -> LLMClient:
    return OpenRouterLLM(model)
