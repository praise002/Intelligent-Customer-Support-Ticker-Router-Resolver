from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from src.core.config import settings

COLLECTION = "knowledge_base"


@dataclass
class KBChunk:
    title: str
    section: str
    content: str


@dataclass
class Retrieved:
    title: str
    section: str
    content: str
    cosine: float


class VectorStore(Protocol):
    def search(self, query: str, k: int) -> list[Retrieved]: ...
    def count(self) -> int: ...


class ChromaVectorStore:
    def __init__(self, embeddings: Embeddings, persist_dir: str | None = None):
        directory = Path(persist_dir or settings.CHROMA_DIR)
        directory.mkdir(parents=True, exist_ok=True)
        self.store = Chroma(
            collection_name=COLLECTION,
            embedding_function=embeddings,
            persist_directory=str(directory),
            collection_metadata={"hnsw:space": "cosine"},
        )

    def reset(self) -> None:
        self.store.delete_collection()
        self.store = Chroma(
            collection_name=COLLECTION,
            embedding_function=self.store.embeddings,
            persist_directory=self.store._persist_directory,
            collection_metadata={"hnsw:space": "cosine"},
        )

    def add(self, chunks: list[KBChunk]) -> None:
        self.store.add_texts(
            texts=[f"{c.title}\n{c.content}" for c in chunks],
            metadatas=[{"title": c.title, "section": c.section, "content": c.content} for c in chunks],
        )

    def search(self, query: str, k: int) -> list[Retrieved]:
        results = self.store.similarity_search_with_score(query, k=k)
        return [
            Retrieved(
                title=doc.metadata["title"],
                section=doc.metadata["section"],
                content=doc.metadata["content"],
                cosine=round(1.0 - float(distance), 4),
            )
            for doc, distance in results
        ]

    def count(self) -> int:
        return self.store._collection.count()
