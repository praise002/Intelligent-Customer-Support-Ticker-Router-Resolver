from pathlib import Path

from src.providers.vector_store import KBChunk


def load_kb_chunks(path: str) -> list[KBChunk]:
    """One chunk per '###' question; the '##' heading is kept as the section."""
    section = ""
    title: str | None = None
    body: list[str] = []
    chunks: list[KBChunk] = []

    def flush() -> None:
        if title and any(line.strip() for line in body):
            chunks.append(KBChunk(title=title, section=section, content="\n".join(body).strip()))

    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            flush()
            title, body = line[4:].strip(), []
        elif line.startswith("## "):
            flush()
            section, title, body = line[3:].strip(), None, []
        elif title is not None:
            body.append(line)
    flush()
    return chunks
