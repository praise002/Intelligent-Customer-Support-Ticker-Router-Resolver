# Support Ticket Router

Submit a support ticket. A background worker classifies it, searches a knowledge base, drafts an answer, checks the draft against the sources, and routes the ticket to one of three outcomes with a named reason:

| Route | Meaning |
|---|---|
| `reply` | The answer is grounded in the knowledge base and can go to the customer as written |
| `review` | An answer exists, but a person checks the draft before it is sent |
| `handoff` | The system should not answer. A person takes the ticket |
| `blocked` | Rejected by the input checks: patterns at the API, then a model check in the worker (not a routing choice) |

The demo knowledge base is **Tidepay**, a made-up cross-border payments app. It has known answers, known gaps and one restricted topic, so every test ticket has a right route. FastAPI, Celery, Postgres, ChromaDB, LangGraph, and OpenRouter for chat, embeddings and rerank.

## How a ticket is routed

```
POST /api/v1/tickets
   |  pattern checks (injection, jailbreak, spam) -- unsafe --> stored as blocked, never queued
   v  safe: stored as pending, queued
Celery worker: classify          issue type, priority, wants_human          (queue: classification)
Celery worker: workflow          (queue: processing, priority queue: high first)
   1. retrieve    LLM rewrites the ticket into a search question, ChromaDB top 10 chunks
   2. rerank      OpenRouter rerank -> top score -> match strength: strong | weak | none
   3. generate    LLM drafts an answer from the top 3 sources
   4. check       LLM verdict on the draft: clean | contradicts_kb | fabricated | restricted_topic
   5. route       pure function, no LLM
GET /api/v1/tickets/{id}         route, reason, strength, score, verdict, sources, draft
```

The route is a pure function of **match strength** and the **verdict**:

| Route | When | Reason stored |
|---|---|---|
| `reply` | strong match and `clean` | none |
| `review` | weak match and `clean`; or `contradicts_kb` | `weak_match`, `contradicts_kb` |
| `handoff` | no match; `fabricated`; `restricted_topic`; the customer asks for a person; a model call failed | `no_match`, `fabrication`, `policy_violation`, `human_requested`, `ai_unavailable` |

There is no blended confidence number and no model self-score. The strength comes from rerank scores measured against answerable and unanswerable tickets, and every decision has a reason. Details: [docs/specs/workflow.md](docs/specs/workflow.md), flow and layering: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Endpoints

All under `/api/v1`. Interactive docs at `/api/v1/docs`.

| Endpoint | What it does |
|---|---|
| `POST /tickets` | Submit a ticket. Returns the id at once with `status: pending` (or `blocked`). Statuses: `pending` (queued), `processing` (a worker has it), `completed`, `failed`, `blocked` |
| `GET /tickets/{id}` | One ticket. Routing fields fill in when the worker finishes |
| `GET /tickets` | List, newest first. Filters: `route`, `status`, `limit`, `offset` |
| `GET /health` | API, database, Redis and the number of knowledge base chunks |

Responses use `{status, message, data}`; errors use `{status: "failure", message, err_code}`.

## Run it

```bash
cp .env.example .env          # set OPENROUTER_API_KEY
make up                       # Postgres, Redis, API, worker, beat
make ingest                   # index data/kb/tidepay-faq.md into ChromaDB
make calibrate                # print scores per test ticket and the answerable/unanswerable ranges
make demo                     # post the 20 test tickets and print the routing table
make demo-short # runs a six-ticket version of this
```

Open http://localhost:8000/api/v1/docs. `data/kb/tidepay-faq.md` is the knowledge base and `tests/fixtures/kb_cases.json` the 20 test tickets (KB answers, paraphrases, partial answers, questions the KB cannot answer, a restricted topic, a request for a human, attacks, and a benign control that contains the word "kill").

Without Docker: start Postgres and Redis, set `DATABASE_URL` and `REDIS_URL`, then `make migrate`, `make serve` and `make worker`. `support-form.html` is a small web form that posts to the API.

### Start and stop (copy and paste)

```bash
# this project
docker compose up -d
docker compose down

# restart my other local containers (stopped while demoing this one)
docker start postgres_nuwell_dev redis_dev supportiq_redis_dev fastapi_nuwell_dev celery_worker_nuwell_dev celery_beat_nuwell_dev adminer_nuwell_dev
```

## Thresholds

`RAG_CONFIDENCE_THRESHOLD` (strong), `RAG_ANSWER_FLOOR` (weak) and `RAG_COSINE_MIN_SCORE` (used only when rerank is down) decide the match strength. The shipped values (0.5, 0.10, 0.35) are starting points taken from a related project. Run `make calibrate` after indexing and set them between the answerable and unanswerable ranges it prints. With 20 tickets this is a small sample, see [docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md).

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

92 tests, none of which call a real model: routing table rows, retrieval strength, guardrails against all 20 cases, knowledge base loading, API behaviour with fake model, store and reranker, and architecture tests that enforce the layering (routers never import repositories, services build no SQL, AI and workflow code never touch the database layer). Tests are named by acceptance id (`test_ac_wf_01_...`) and map to the specs in `docs/specs/`.

## Project layout

```
src/
  main.py            app factory
  core/              settings, logging, error registry, response envelope, health
  tickets/           router -> service -> repository, models, schemas, pipeline, Celery tasks
  workflow/          LangGraph graph, nodes, state, pure routing function
  ai/                classifier, retrieval (match strength), groundedness check, prompt builders, guardrails
  providers/         OpenRouter chat / embeddings / rerank, Chroma store, KB loader
scripts/             ingest_kb.py, calibrate.py, demo.py
data/kb/             the Tidepay knowledge base
docs/                specs, features, plans, architecture, known issues
```