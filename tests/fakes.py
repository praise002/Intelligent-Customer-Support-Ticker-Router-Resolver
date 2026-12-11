from src.ai.classifier import TicketClassification
from src.ai.groundedness import GroundednessResult
from src.providers.llm import Completion
from src.providers.vector_store import Retrieved
from src.tickets.enums import Verdict


class FakeLLM:
    def __init__(self) -> None:
        self.verdict = Verdict.clean
        self.fail_answer = False
        self.calls: list[str] = []

    async def structured(self, messages, schema):
        text = str(messages[-1].content).lower()
        if schema is GroundednessResult:
            self.calls.append("groundedness")
            return GroundednessResult(verdict=self.verdict, reason="fake")
        self.calls.append("classify")
        wants_human = "real person" in text or "talk to a person" in text
        issue = "fees" if "fee" in text else "general"
        return TicketClassification(
            issue_type=issue, priority="low", wants_human=wants_human, reasoning="fake"
        )

    async def complete(self, messages, tools=None):
        self.calls.append("answer")
        if self.fail_answer:
            raise RuntimeError("provider down")
        return Completion(text="Hi, here is the answer.\n\nHalcyon Pay Support")


class FakeStore:
    def __init__(self, chunks: list[Retrieved] | None = None) -> None:
        self.chunks = chunks if chunks is not None else []

    def search(self, query: str, k: int):
        return self.chunks[:k]

    def count(self) -> int:
        return len(self.chunks)


class FakeReranker:
    def __init__(self, scores: list[float] | None = None) -> None:
        self.scores = scores

    async def rerank(self, query, documents):
        if self.scores is None:
            return None
        return self.scores[: len(documents)]


def chunk(title: str = "Withdrawal fees", cosine: float = 0.8) -> Retrieved:
    return Retrieved(title=title, section="Fees", content=f"{title} answer text.", cosine=cosine)
