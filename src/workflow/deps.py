from dataclasses import dataclass

from src.providers.llm import LLMClient
from src.providers.rerank import Reranker
from src.providers.vector_store import VectorStore


@dataclass
class Deps:
    llm: LLMClient
    store: VectorStore
    reranker: Reranker


_deps: Deps | None = None


def set_deps(deps: Deps | None) -> None:
    global _deps
    _deps = deps


def get_deps() -> Deps:
    global _deps
    if _deps is None:
        from src.providers.embeddings import build_embeddings
        from src.providers.llm import build_llm
        from src.providers.rerank import OpenRouterReranker
        from src.providers.vector_store import ChromaVectorStore

        _deps = Deps(
            llm=build_llm(),
            store=ChromaVectorStore(build_embeddings()),
            reranker=OpenRouterReranker(),
        )
    return _deps
