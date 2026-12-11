import logging
from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from langchain_core.messages import BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from src.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

MAX_TOOL_CALLS = 2


@dataclass
class Completion:
    text: str
    tool_results: list[str] = field(default_factory=list)


class LLMClient(Protocol):
    async def structured(self, messages: list[BaseMessage], schema: type[T]) -> T: ...

    async def complete(
        self, messages: list[BaseMessage], tools: list[BaseTool] | None = None
    ) -> Completion: ...


class OpenRouterLLM:
    def __init__(self) -> None:
        self.model = ChatOpenAI(
            model=settings.LLM_MODEL,
            api_key=settings.OPENROUTER_API_KEY,
            base_url=settings.OPENROUTER_BASE_URL,
            temperature=0.1,
            timeout=settings.LLM_TIMEOUT_SECONDS,
            max_retries=1,
        )

    async def structured(self, messages: list[BaseMessage], schema: type[T]) -> T:
        runnable = self.model.with_structured_output(schema)
        return await runnable.ainvoke(messages)

    async def complete(
        self, messages: list[BaseMessage], tools: list[BaseTool] | None = None
    ) -> Completion:
        if not tools:
            response = await self.model.ainvoke(messages)
            return Completion(text=str(response.content))

        by_name = {tool.name: tool for tool in tools}
        response = await self.model.bind_tools(tools).ainvoke(messages)
        tool_results: list[str] = []
        if response.tool_calls:
            messages = [*messages, response]
            for call in response.tool_calls[:MAX_TOOL_CALLS]:
                tool = by_name.get(call["name"])
                output = (
                    await tool.ainvoke(call["args"]) if tool else "unknown tool"
                )
                tool_results.append(f"{call['name']}: {output}")
                messages.append(ToolMessage(content=str(output), tool_call_id=call["id"]))
            response = await self.model.ainvoke(messages)
        return Completion(text=str(response.content), tool_results=tool_results)


def build_llm() -> LLMClient:
    return OpenRouterLLM()
