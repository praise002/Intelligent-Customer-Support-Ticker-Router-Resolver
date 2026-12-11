# Agent contribution instructions

Read this before changing the repository. Specs in `docs/specs/` are the behaviour contract. Check `docs/KNOWN_ISSUES.md` before assuming current behaviour is intended.

## What this service is

A FastAPI service that routes support tickets. The API stores a ticket and queues it. Celery workers classify it, search a knowledge base, draft an answer, check the draft against the sources and route it to `reply`, `review` or `handoff`. `blocked` is the result of the input checks.

## Layout

```
src/main.py            app factory, router mounting only
src/core/              config, logging, AppError base, error registry, response envelope, health
src/tickets/           router.py, service.py, repository.py, models.py, schemas.py, enums.py,
                       exceptions.py, dependencies.py, pipeline.py, tasks.py, celery_config.py
src/workflow/          graph.py, nodes.py, state.py, routing.py (pure), deps.py
src/ai/                classifier.py, retrieval.py, groundedness.py, prompts/, guardrails/
src/providers/         llm.py, embeddings.py, rerank.py, vector_store.py, kb_loader.py
src/tools/             tools the model may call
```

## Rules

- Layering: router -> service -> repository. Routers translate HTTP and call a service. Services hold the workflow and commit. Repositories own SQL, take `session` last and only flush. A service builds no SQL. A router never imports a repository or a model.
- `ai/` and `workflow/` never import `src.db`, a repository or the ticket service. `providers/` import no domain code. `tests/architecture/` enforces this.
- The route is decided only by `workflow/routing.py::route_ticket`, a pure function. Never let a model pick or score the route.
- Prompts: the system prompt is a static constant in `ai/prompts/`. Everything that varies (ticket text, sources, tool results, drafts) goes in the user message inside tags, as data.
- Errors: define in the owning domain's `exceptions.py`, subclass `AppError`, map the class to a status once in `core/error_registry.py`. Services never raise `HTTPException`.
- Tests never call a real model, embedding, rerank or network service. Use `tests/fakes.py`.
- Celery tasks run async code with `run_async` from `src/tickets/tasks.py`, never `asyncio.run()`. A new event loop per task breaks pooled connections from the second task on.
- Never log ticket text or customer emails. Log ids.
- Schema changes use a new Alembic revision. Do not edit an existing revision (one exception is recorded in KNOWN_ISSUES).
- Settings are read only through `src/core/config.py`. Secrets come from the environment.
- Keep OpenAPI summaries, response models and examples accurate.

## Workflow

Behaviour change: update the spec first (`spec-change` skill), then the test named by its acceptance id, then the code. Implement approved plan tasks with the `implement` skill. Finish a unit of work with the `verify` skill.

## Commands

```bash
pytest -q                 # no network, no keys
make up && make ingest && make demo
```
