"""Rebuild the Chroma index from the knowledge base file. Needs OPENROUTER_API_KEY."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.config import settings  # noqa: E402
from src.providers.embeddings import build_embeddings  # noqa: E402
from src.providers.kb_loader import load_kb_chunks  # noqa: E402
from src.providers.vector_store import ChromaVectorStore  # noqa: E402


def main() -> None:
    chunks = load_kb_chunks(settings.KB_PATH)
    store = ChromaVectorStore(build_embeddings())
    store.reset()
    store.add(chunks)
    print(f"Indexed {store.count()} chunks from {settings.KB_PATH} into {settings.CHROMA_DIR}")


if __name__ == "__main__":
    main()
