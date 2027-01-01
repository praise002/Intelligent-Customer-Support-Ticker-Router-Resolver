import ast
from pathlib import Path

SRC = Path("src")


def imports_of(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def files(pattern: str) -> list[Path]:
    return sorted(SRC.glob(pattern))


def test_ac_arch_01_router_never_imports_repository_or_models():
    for path in files("**/router.py"):
        bad = {i for i in imports_of(path) if i.endswith(".repository") or i.endswith(".models") or i == "sqlalchemy"}
        assert not bad, f"{path}: {bad}"


def test_ac_arch_02_service_builds_no_sql():
    for path in files("**/service.py"):
        bad = {
            i for i in imports_of(path)
            if i.startswith("sqlalchemy") and i not in {"sqlalchemy.ext.asyncio", "sqlalchemy.ext.asyncio.AsyncSession"}
        }
        assert not bad, f"{path}: {bad}"


def test_ac_arch_03_ai_and_workflow_never_touch_the_database_layer():
    for path in files("ai/**/*.py") + files("workflow/*.py"):
        bad = {
            i for i in imports_of(path)
            if i.startswith("src.db") or i.endswith(".repository") or i == "src.tickets.service"
        }
        assert not bad, f"{path}: {bad}"


def test_ac_arch_04_providers_do_not_import_domain_code():
    for path in files("providers/*.py"):
        bad = {i for i in imports_of(path) if i.startswith(("src.tickets", "src.workflow", "src.ai"))}
        assert not bad, f"{path}: {bad}"


def test_ac_arch_05_no_zendesk_slack_or_old_route_names():
    forbidden = ("zendesk", "slack", "auto_resolve", "human_review", "escalate")
    for path in SRC.rglob("*.py"):
        text = path.read_text().lower()
        assert not any(word in text for word in forbidden), path
