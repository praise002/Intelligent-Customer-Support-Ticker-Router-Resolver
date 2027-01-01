# Architecture

```
Customer / web form
   | POST /api/v1/tickets
   v
FastAPI router -> service -> repository -> Postgres
   |  pattern checks; unsafe -> blocked, stop (a model check follows in the worker)
   |  commit, then enqueue
   v
Redis (Celery broker)
   |-- queue classification --> task classify_ticket : LLM -> issue_type, priority, wants_human
   |                              then queues process_ticket with priority weight (10 / 5 / 1)
   |-- queue processing (priority) --> task process_ticket : LangGraph workflow
   v
LangGraph:  retrieve (Chroma) -> rerank (OpenRouter) -> generate (LLM)
            -> check_grounding (LLM) -> route (pure function)
   v
Postgres: route, reason, strength, score, verdict, sources, draft
   ^
GET /api/v1/tickets/{id}
```

## Layers

| Layer | Owns | May import |
|---|---|---|
| `tickets/router.py` | HTTP only | service, schemas, dependencies |
| `tickets/service.py` | workflow rules, commits | repository, guardrails, models |
| `tickets/repository.py` | all SQL, flush only | models |
| `tickets/pipeline.py`, `tasks.py` | background orchestration | service, ai, workflow |
| `workflow/` | graph, nodes, `routing.py` | ai, providers (through `Deps`), tickets enums |
| `ai/` | classifier, retrieval, groundedness, prompts, guardrails | providers, tickets enums |
| `providers/` | OpenRouter chat, embeddings, rerank; Chroma | config only |

`workflow/deps.py` holds the chat client, vector store and reranker. Tests replace them with fakes. Celery workers build them on first use.

## Why a background job

Classification, retrieval, rerank and two model calls take several seconds and can fail. The endpoint stores the ticket and returns at once. The `processing` queue is a priority queue, so high-priority tickets are routed first. `acks_late`, retries and the 30 minute recovery task mean a ticket is not lost if a worker dies.

## Failure behaviour

| Failure | Result |
|---|---|
| Rerank down or slow | cosine order, no weak band |
| Retrieval or answer call fails | `handoff`, `ai_unavailable` |
| Groundedness reply unusable | verdict `fabricated`, so `handoff` |
| Classification fails 3 times | `status: failed`, `handoff`, `ai_unavailable` |
| Worker dies mid-task | task is redelivered (`acks_late`); stuck tickets are re-queued after 30 minutes |
