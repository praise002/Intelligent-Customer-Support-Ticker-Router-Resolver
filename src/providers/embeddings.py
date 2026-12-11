from langchain_openai import OpenAIEmbeddings

from src.core.config import settings


def build_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        api_key=settings.OPENROUTER_API_KEY,
        base_url=settings.OPENROUTER_BASE_URL,
        check_embedding_ctx_length=False,
    )
