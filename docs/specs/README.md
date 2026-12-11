# Specs

One spec per domain. Rules are `R-...`, acceptance criteria `AC-...`. Each AC has a test whose name contains its id in lower case with underscores (`AC-WF-01` -> `test_ac_wf_01_...`).

| Spec | Covers | Tests |
|---|---|---|
| [tickets.md](tickets.md) | The HTTP API, ticket lifecycle, background jobs | `tests/integration/test_tickets_api.py` |
| [workflow.md](workflow.md) | Retrieval strength, groundedness verdict, the route function, thresholds | `tests/unit/test_routing.py`, `tests/unit/test_retrieval.py`, `tests/unit/test_kb.py` |
| [guardrails.md](guardrails.md) | Input checks before any model call | `tests/unit/test_guardrails.py` |
| Architecture | Layering rules | `tests/architecture/test_layering.py` (`AC-ARCH-01` to `AC-ARCH-05`) |
