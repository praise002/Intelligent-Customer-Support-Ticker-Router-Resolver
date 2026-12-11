from src.ai.classifier import TicketClassification
from src.ai.groundedness import GroundednessResult
from src.providers.vector_store import Retrieved
from src.tickets.enums import Verdict


class FakeLLM:
    def __init__(self) -> None:
        self.verdict = Verdict.clean
        self.fail_answer = False
        self.fail_rewrite = False
        self.guard_reply = "safe\nOrdinary support request."
        self.classification = None  # set to a TicketClassification to override the default
        self.calls: list[str] = []

    async def structured(self, messages, schema):
        text = str(messages[-1].content).lower()
        if schema is GroundednessResult:
            self.calls.append("groundedness")
            return GroundednessResult(verdict=self.verdict, reason="fake")
        self.calls.append("classify")
        if self.classification is not None:
            return self.classification
        wants_human = "real person" in text or "talk to a person" in text
        issue = "fees" if "fee" in text else "general"
        return TicketClassification(
            issue_type=issue, priority="low", wants_human=wants_human, reasoning="fake"
        )

    async def complete(self, messages):
        if "before any other system reads it" in str(messages[0].content):
            self.calls.append("guardrail")
            return self.guard_reply
        if "search question" in str(messages[0].content):
            self.calls.append("rewrite")
            if self.fail_rewrite:
                raise RuntimeError("provider down")
            return "What is the fee to withdraw 250,000 naira to a Nigerian bank?"
        self.calls.append("answer")
        if self.fail_answer:
            raise RuntimeError("provider down")
        return "Hi, here is the answer.\n\nTidepay Support"


class FakeStore:
    def __init__(self, chunks: list[Retrieved] | None = None) -> None:
        self.chunks = chunks if chunks is not None else []
        self.queries: list[str] = []

    def search(self, query: str, k: int):
        self.queries.append(query)
        return self.chunks[:k]

    def count(self) -> int:
        return len(self.chunks)


class FakeReranker:
    def __init__(self, scores: list[float] | None = None) -> None:
        self.scores = scores
        self.per_call: list[list[float] | None] = []  # if set, one entry per call, in order
        self.queries: list[str] = []

    async def rerank(self, query, documents):
        self.queries.append(query)
        scores = self.per_call.pop(0) if self.per_call else self.scores
        if scores is None:
            return None
        return scores[: len(documents)]


def chunk(title: str = "Withdrawal fees", cosine: float = 0.8) -> Retrieved:
    return Retrieved(title=title, section="Fees", content=f"{title} answer text.", cosine=cosine)
