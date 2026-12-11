import os
import tempfile

_db_dir = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_db_dir}/test.db"
os.environ.setdefault("OPENROUTER_API_KEY", "test-key-not-used")

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from src.db import models  # noqa: E402,F401
from src.db.session import engine  # noqa: E402
from src.main import create_app  # noqa: E402
from src.tickets.dependencies import get_enqueue  # noqa: E402
from src.workflow.deps import Deps, set_deps  # noqa: E402
from tests.fakes import FakeLLM, FakeReranker, FakeStore  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def database():
    async with engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.drop_all)
        await conn.run_sync(SQLModel.metadata.create_all)
    yield


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def fake_store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def fake_reranker() -> FakeReranker:
    return FakeReranker()


@pytest.fixture(autouse=True)
def deps(fake_llm, fake_store, fake_reranker):
    set_deps(Deps(llm=fake_llm, store=fake_store, reranker=fake_reranker))
    yield
    set_deps(None)


@pytest.fixture
def queued() -> list[str]:
    return []


@pytest_asyncio.fixture
async def client(queued):
    app = create_app()
    app.dependency_overrides[get_enqueue] = lambda: queued.append
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1") as c:
        yield c
