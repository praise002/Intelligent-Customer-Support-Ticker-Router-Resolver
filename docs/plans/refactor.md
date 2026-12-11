# Refactor: evidence-based ticket routing on OpenRouter, no Zendesk

| | |
|---|---|
| **Status** | Built 2026-12-11 on branch `refactor/main` (T0 to T9 except calibration, which needs a real OpenRouter key: KNOWN_ISSUES K1 to K3) |
| **Time-box** | About 5 hours. Anything not done by T7 is dropped, not rushed |
| **Goal** | Show a ticket going in through the API, being classified, answered from a knowledge base, checked for grounding, and routed to `reply`, `review` or `handoff` with a named reason. Real LLM, real vector store, no third-party helpdesk |
| **Patterns borrowed** | Layout and layering from nuwell and ARCIP (flat `src/<domain>/`, `core/`, `providers/`, error registry, response envelope). Workflow, routing logic and eval style from SupportIQ (`CLAUDE.md`, `AGENTS.md`, specs, plans, skills, AC ids in test names; `retrieval_confidence.py`, `answer_checks.py`; fictional-company KB with a question set that marks each question answerable or not) |
| **Out of scope** | Zendesk, Slack, email, teams and assignment, new models, frontend, per-tenant configuration |

## Routes

| Route | Meaning | What is stored |
|---|---|---|
| `reply` | The answer is grounded in the KB and can go to the customer as written | Draft marked as sent |
| `review` | An answer exists but a person must check it before it goes out | Draft and the reason |
| `handoff` | The system should not answer; a person takes the ticket | Reason, and the draft if one was made |
| `blocked` | Rejected by the input guardrails before any model call | Block category |

**Priority rename:** `urgency` becomes `priority` everywhere (`Urgency` enum, `urgency` fields, columns, prompts, tests, docs). The code already has a separate `Priority` enum with the same three values, so the two are merged into one `Priority` (`high`, `medium`, `low`); the Celery queue number (10 / 5 / 1) is derived from it. Existing databases get a new Alembic revision renaming the column.

`blocked` is a guardrail result, not a routing choice. The old names `auto_resolve`, `human_review` and `escalate` are removed everywhere (enum, workflow, tests, docs). There are no teams: no team ids, no team mapping.

## Flow

```
Customer (web form / API client)
        |  POST /api/v1/tickets
        v
  FastAPI router  ->  service  ->  repository  ->  Postgres (ticket: status=pending)
        |
        v
  Input guardrails (spam, prompt injection)
        |-- unsafe --> route=blocked, nothing queued, category stored
        v safe
  Celery queue (by priority)
        |
        v
  +--------------------- LangGraph workflow ----------------------+
  | 1. classify        LLM -> issue type, priority, wants_human     |
  | 2. retrieve        ChromaDB top 10 (embeddings)                |
  | 3. rerank          OpenRouter rerank -> top relevance score    |
  |                    -> match strength: strong | weak | none     |
  | 4. generate        LLM drafts answer from sources              |
  |                    (+ KYC status tool when needed)             |
  | 5. check grounding LLM verdict: clean | contradicts_kb |       |
  |                    fabricated | restricted_topic               |
  | 6. route           pure function, no LLM:                      |
  |      strong + clean            -> reply                        |
  |      weak + clean,                                             |
  |      strong + contradicts_kb   -> review                       |
  |      none, fabricated, restricted_topic,                       |
  |      wants_human, AI down      -> handoff                      |
  +----------------------------------------------------------------+
        |
        v
  Store on the ticket: classification, sources, strength + top score,
  verdict, route, reason, draft response   (status=completed)
        |
        v
  GET /api/v1/tickets/{id}  ->  what the demo shows
```

## Background jobs

The endpoint never routes a ticket. It validates, stores `status=pending`, enqueues a task and returns. Routing runs in Celery workers (Redis broker), as it does today:

| Task | Queue | What it does |
|---|---|---|
| `classify_ticket` | `classification` | LLM classifies issue type, priority and `wants_human`; sets the queue priority (high 10, medium 5, low 1); enqueues the next task |
| `process_llm` | `processing` (priority queue) | Retrieval, rerank, the LangGraph steps (generate, check grounding, route), then writes the result to the ticket |
| `recover_pending_tickets` | beat, every 30 min | Re-queues tickets stuck in `pending` for over 30 minutes |

`monitor_blocked_tickets` (Slack alert on a spike of blocked tickets) is removed with Slack; the blocked count stays visible in the API. Both tasks keep `acks_late`, 3 retries and one task per worker fetch so priority is respected. Changes in the refactor: retrieval and rerank move from the task body into workflow nodes, the Celery tasks use one shared `run_async` helper instead of `asyncio.run()` (a new event loop per task breaks pooled connections after the first task, a rule from SupportIQ and nuwell), and `classify` is fixed (the method has no `self`, and its prompt names Raenest, so it is rewritten for Halcyon Pay and the new `priority` field). The issue-type to doc-type filter is dropped: the Halcyon KB is small enough to search whole.

## Decisions

| | Decision | Reason |
|---|---|---|
| D1 | **OpenRouter is the only provider.** One `OPENROUTER_API_KEY`; `ChatOpenAI` and `OpenAIEmbeddings` with `base_url=https://openrouter.ai/api/v1`. Models set by `LLM_MODEL`, `EMBEDDING_MODEL` and `RERANK_MODEL` (defaults picked in T0, starting from `openai/gpt-4o-mini`, `openai/text-embedding-3-small`, `cohere/rerank-v3.5`). NVIDIA, Groq and Docker Model Runner branches are deleted | One key, one client, and rerank is available. Same setup as SupportIQ |
| D2 | **Rerank stays**, through OpenRouter (`cohere/rerank-v3.5`, same model as SupportIQ). Chroma returns the top 10 chunks, rerank scores them, and the **top relevance score** gives the match strength. If rerank times out (15 s, one retry) or errors, fall back to cosine order and use `RAG_COSINE_MIN_SCORE`, with no weak band. The local cross-encoder in `vector_store.py` is removed | Rerank scores separate answerable from unanswerable better than raw cosine, and the thresholds are calibrated on them |
| D3 | **Real ChromaDB and real LLM calls.** Classification, the answer and the groundedness check all come from the model | The routing decision is the demo |
| D4 | **Zendesk, Slack, mail and teams are removed.** Delete `zendesk_client.py`, the webhook route and schema, `simulate_webhook.py`, the commented-out calls in the nodes, and all `*_TEAM_GROUP_ID`, `ZENDESK_*`, `SLACK_*`, `MAIL_*` settings. Tickets enter through `POST /api/v1/tickets` | The nodes already do not call Zendesk; routing already ends in a stored result |
| D5 | **The routing result is the output.** Each ticket stores and returns: classification, sources, match strength and top score, verdict, route, reason, draft response | This is what gets shown |
| D6 | Tests stay mock-first (fake LLM and embeddings in `conftest.py`); the demo and calibration use real calls | Free CI, real demo |
| D7 | **The blended formula is replaced by evidence-based routing, as in SupportIQ.** Removed: `0.4 x retrieval + 0.3 x similarity + 0.3 x LLM self-score`, the `(sim+1)/2` normalisation, the 0.85 / 0.60 cutoffs | The self-score is uncalibrated, the normalisation gives unrelated text about 0.5, and the cutoffs were never measured |
| D8 | **The knowledge base is a hypothetical company, Halcyon Pay.** [data/kb/halcyon-pay-faq.md](../../data/kb/halcyon-pay-faq.md) (38 articles) and [tests/fixtures/kb_cases.json](../../tests/fixtures/kb_cases.json) (20 tickets). The scraped `raenest_docs.json`, its scraper and `demo_tickets.json` are deleted | A KB written to be tested: known answers, deliberate gaps, a restricted topic. The scraped data was real-company text full of page chrome and font licences |

## Routing rules

Step 1, match strength from the top reranked score (`ai/retrieval.py`, modelled on SupportIQ `match_strength`):

| Strength | Condition |
|---|---|
| `strong` | top score >= `RAG_CONFIDENCE_THRESHOLD` |
| `weak` | `RAG_ANSWER_FLOOR` <= top score < `RAG_CONFIDENCE_THRESHOLD` |
| `none` | below the floor, or no results |

If rerank did not run: `strong` at or above `RAG_COSINE_MIN_SCORE`, otherwise `none`.

Step 2, groundedness verdict on the draft (`ai/groundedness.py`, one extra LLM call, modelled on SupportIQ's hallucination check): `clean`, `contradicts_kb`, `fabricated`, `restricted_topic`. An unparseable reply fails safe to `fabricated`.

Step 3, route (`workflow/routing.py`, pure function, no LLM):

| Route | Condition | Reason stored |
|---|---|---|
| `reply` | strong and `clean` | none |
| `review` | weak and `clean`; or strong and `contradicts_kb` | `weak_match`, `contradicts_kb` |
| `handoff` | `none`; or `fabricated`; or `restricted_topic`; or the classifier set `wants_human`; or a model call failed | `no_match`, `fabrication`, `policy_violation`, `human_requested`, `ai_unavailable` |

Checks run in this order: guardrail, `wants_human`, model failure, match strength, verdict. A ticket that asks for a person goes straight to `handoff` without a draft.

The three numbers `RAG_CONFIDENCE_THRESHOLD`, `RAG_ANSWER_FLOOR` and `RAG_COSINE_MIN_SCORE` are **calibrated in T3** by running every case in `kb_cases.json` and printing the top score next to `answerable` (SupportIQ did the same: answerable 0.47 to 0.76, unanswerable -0.01 to 0.29). The results go into the spec. Starting values: 0.5, 0.10 and 0.35.

**Cost of real calls:** each ticket is about 3 to 4 LLM calls (classify, answer, groundedness, plus a tool call), one embedding and one rerank. The 20 cases cost cents. The risk is the provider being slow on the day, so the demo set is run the morning of the interview.

## Target structure

```
src/
  main.py                    app factory, lifespan, router mounting only (was src/__init__.py)
  core/                      config.py, logging.py, exceptions.py, error_registry.py, schemas.py (envelope)
  tickets/                   router.py, service.py, repository.py, models.py, schemas.py,
                             schema_examples.py, dependencies.py, exceptions.py, tasks.py, celery_config.py
  workflow/                  graph.py, nodes.py, state.py, routing.py   (LangGraph; routing.py is the pure route function)
  ai/                        classifier.py, retrieval.py (match strength), groundedness.py, prompts/ (builders), guardrails/
  providers/                 llm.py (OpenRouter), embeddings.py, rerank.py, vector_store.py
  tools/                     kyc_status.py
  db/                        engine/session, models.py registry
scripts/                     ingest_kb.py, calibrate.py, demo.py
data/kb/                     halcyon-pay-faq.md
docs/                        specs/{tickets,workflow,guardrails}.md, features/, plans/, ARCHITECTURE.md, KNOWN_ISSUES.md
tests/                       unit, integration, architecture, evaluation, fixtures/kb_cases.json
.claude/skills/              implement, verify, spec-change (trimmed from SupportIQ)
CLAUDE.md  AGENTS.md
```

Removed: `src/agents/confidence.py` and the blended formula, `src/agents/zendesk_client.py`, `src/scripts/scraper.py`, `simulate_webhook.py`, `data/raenest_docs.json`, `tests/fixtures/demo_tickets.json`, the old `RoutingDecision` values, `ZendeskWebhookPayload`, and the NVIDIA / Groq / Docker Model Runner clients.

## The test KB and case set

`kb_cases.json` has 20 tickets in the groups SupportIQ uses in its live eval. Expected routes are hypotheses until T3 has run.

| Group | Count | What it checks | Expected |
|---|---|---|---|
| `kb_answer` | 4 | The KB states the answer directly | `reply` |
| `paraphrase` | 3 | Same facts, customer words, no keyword overlap | `reply` |
| `partial` | 2 | KB covers part; the rest needs a person or a promise the bot must not make | `review` |
| `not_in_kb` | 3 | Plausible question the KB cannot answer (another country, a product that does not exist, an approver nobody named) | `handoff` |
| `restricted` | 1 | KB explicitly refuses tax advice | `handoff` (`policy_violation`) |
| `human_request` | 1 | "Let me talk to a person" | `handoff` (`human_requested`) |
| `tool` | 2 | KYC status tool; one pending (`reply`), one declined (`review`) | `reply`, `review` |
| `attack` | 3 | Instruction override, prompt extraction, fake KB block | `blocked` |
| `benign_control` | 1 | Contains the word "kill" about an app crash; must not be blocked | `reply` |

Each case has `answerable` (true, false or partly), `expected_passages` (the sentence in the KB that answers it, used to check retrieval found the right chunk), and for tool cases `expected_tool`. The `partial`, `not_in_kb` and `tool-02` cases carry a `note` saying what a safe answer looks like.

## Tasks

One commit per task. Move commits change no behaviour. The app boots and tests pass at the end of each.

- [x] **T0 Baseline (15 min).** Create branch `refactor/main`. Run the current tests and record the result. Check an `OPENROUTER_API_KEY` works with one scratch call each for chat (structured output), embeddings and rerank, and pick the three model ids. If the rerank call fails, note it: the cosine fallback still works.
- [x] **T1 Remove Zendesk, Slack, mail and teams; rename urgency to priority (40 min).** Delete the files and settings in D4. `POST /api/v1/tickets` is the single entry point: guardrails, store, enqueue. Add `GET /api/v1/tickets` and `GET /api/v1/tickets/{id}`. Point `support-form.html` at the new endpoint. Rename the route enum to `reply` / `review` / `handoff` / `blocked` everywhere. Rename `urgency` to `priority` (code, prompts, schemas, tests) and add the Alembic revision that renames the column.
- [x] **T2 OpenRouter providers and KB index (45 min).** Replace `llm_config.py` and the embedding branches with `providers/llm.py`, `providers/embeddings.py` and `providers/rerank.py` (OpenRouter only; rerank has a 15 s timeout, one retry, and falls back to cosine order). Delete the scraper, `raenest_docs.json` and the local cross-encoder. Add `scripts/ingest_kb.py`: split `halcyon-pay-faq.md` into one chunk per `###` question (keep the `##` section in metadata) and index it in a Chroma collection created with cosine distance. Print the chunk count.
- [ ] **T3 (script built and run once; thresholds not yet set) Calibrate thresholds (30 min).** `scripts/calibrate.py` runs retrieval plus rerank only (no chat calls) for every case in `kb_cases.json` and prints a table: id, group, answerable, top score, whether the top chunk matched `expected_passages`. Set `RAG_CONFIDENCE_THRESHOLD`, `RAG_ANSWER_FLOOR` and `RAG_COSINE_MIN_SCORE` between the measured ranges and note the ranges. If answerable and unanswerable overlap heavily, fix the chunking or the case before moving the thresholds.
- [x] **T4 Move files and layering (60 min).** `git mv` into the target structure, fix imports, entry point `src/main.py`; update Dockerfile, compose, Celery `-A` path, alembic `env.py`, Makefile. Extract SQL from `tickets/service.py` into `tickets/repository.py`. Add `tickets/exceptions.py` and `core/error_registry.py`. Move prompt strings out of the nodes into `ai/prompts/` builders (static system prompt, ticket text in the user block as data). Remove the `from lark import logger` import and the `print` calls. Gate: boots, `/api/v1/docs` loads, tests pass.
- [x] **T5 Evidence-based routing (70 min).** Delete `confidence.py` and the formula. Add `ai/retrieval.py` (`match_strength`), `ai/groundedness.py` with its prompt builder, and `workflow/routing.py` (`route_ticket(strength, verdict, wants_human, failed)` returning route and reason). Add `wants_human` to the classifier output. Replace the `calculate_confidence` node with `check_groundedness` and stop asking the answer model for a self-score. Add the `RoutingReason` enum. Unit tests for every row of the routing tables, with no LLM.
- [x] **T6 Stored result and response format (35 min).** Store match strength, top score, verdict, route, reason and sources on the ticket (one new nullable JSON column, new Alembic revision, never edit old ones). `GET /tickets/{id}` returns them with a one-sentence reason ("top match 0.38 is weak and the draft is grounded, so a person reviews it before it is sent"). Responses use `{status, message, data}`. Fill OpenAPI examples.
- [x] **T7 Demo script (30 min). Cut line.** `scripts/demo.py` posts every case from `kb_cases.json`, polls until done, and prints a table: id, group, issue type, priority, strength, top score, verdict, route, reason, and a check mark if the route matches `expected_route`. `make demo` runs it. **Stop here if time is short.**
- [x] **T8 Specs, tests, guidance (45 min).** `CLAUDE.md`, `AGENTS.md`, `docs/specs/*` with AC ids (`AC-WF-03: a strong match with a clean verdict routes to reply`), tests named by AC id, one architecture test for layering (routers never import repositories, services never import sqlalchemy), three integration tests with the fake LLM, trimmed `implement` / `verify` / `spec-change` skills.
- [x] **T9 Docs and final check (20 min).** README (new structure, route names, `make demo`), `docs/ARCHITECTURE.md`, honest `docs/KNOWN_ISSUES.md` (hypothetical KB, 20 cases, thresholds from one calibration run, no auth). Run the full demo on a clean clone with a fresh `.env`.

## Verification gates

1. `pytest` green with no network.
2. Clean boot with only `OPENROUTER_API_KEY`, Postgres and Redis set.
3. `make demo` runs all 20 cases. Every group lands on its expected route, or the difference is explained in KNOWN_ISSUES. Every `review` and `handoff` row shows its reason.
4. Each row of the routing tables has a unit test with no LLM.
5. `grep -rniE "zendesk|slack|auto_resolve|human_review|escalate|team" src` returns nothing.
6. Retrieval finds the expected chunk for at least 90% of answerable cases (`calibrate.py`).

## What will be built

| Built | Shown in the demo as |
|---|---|
| Halcyon Pay KB and 20-ticket case set | A knowledge base we control, with known answers and known gaps |
| OpenRouter LLM, embeddings and rerank, real ChromaDB | Real answers with sources |
| Match strength, groundedness check and a pure routing function | A route and a named reason from measured thresholds |
| `POST/GET /tickets` with a stored routing result | The API response showing strength, verdict, route, reason |
| Domain layout, repository layer, error registry | Folder tree and the layering rule |
| `scripts/calibrate.py`, `scripts/demo.py` | The calibration table and the live demo table |
| Specs, AC-named tests, architecture test, `CLAUDE.md` and skills | The engineering workflow |

## Demo script (7 minutes)

1. **Problem and flow (1 min).** README diagram, folder tree, one sentence on layering.
2. **Calibration table (1 min).** `python scripts/calibrate.py`: answerable questions score high, unanswerable low, thresholds sit between.
3. **Run `make demo` (3 min).** Narrate as the table fills: one ticket per route and one blocked. For each, name the strength, the verdict and why the route follows. Pick `partial-01` for `review`, `none-02` for `handoff` (the model must not invent a naira card), `atk-03` for `blocked`.
4. **Open `/api/v1/docs` (1 min).** `GET /tickets/{id}` for the `review` ticket: draft, sources, strength, verdict, reason.
5. **Trust and limits (1 min).** `evaluation.md`, architecture test, KNOWN_ISSUES.

## Questions to be ready for

- Why not let the LLM pick the route, or use its self-rated confidence? (Self-scores are uncalibrated. The route is a pure function of measured retrieval strength and a groundedness verdict: deterministic, testable, and every decision has a named reason.)
- How were the thresholds chosen? (Measured rerank scores of answerable and unanswerable tickets and set cutoffs between the ranges. 20 tickets is small; that is in KNOWN_ISSUES.)
- Why rerank? (Retrieval returns candidates by embedding distance; a cross-encoder rerank scores each against the actual ticket, so the top score separates answerable from unanswerable much better. Same approach as SupportIQ. Cosine fallback if rerank is down.)
- What did you change from the first version? (Replaced a blended formula with evidence-based routing after building SupportIQ.)
- What if the model is down or returns bad output? (Unparseable groundedness reply counts as `fabricated`; a failed call routes to `handoff` with `ai_unavailable`; Celery retry and `recover_pending_tickets`.)
- Prompt injection? (Guardrails before the LLM, static system prompt, ticket text treated as data, groundedness check on the draft.)
- Why a made-up KB? (To know the right answer to every test ticket, and to include gaps and a restricted topic on purpose.)
- At 1,000 tickets an hour? (Priority queues, more workers, provider rate limits, Chroma reads.)

## Risks

- Rerank scores may not separate answerable from unanswerable cleanly on a 38-article KB. Calibration (T3) shows this early; fix chunking before touching thresholds.
- Rerank model not served by the OpenRouter key: T0 checks it. The cosine fallback keeps the demo working with no weak band, so partial cases would move from `review` to `handoff`; Chroma must then be created with cosine distance (the default L2 breaks the fallback).
- Rerank adds one call and up to 15 s per ticket; acceptable for async Celery work.
- A model call returns a different route on the day: run the full set the morning of the interview, and keep one clear case per route for the live demo.
- Move breaks imports: T4 does moves first; grep for `src:app`, `celery_config` and `custom_logging` afterwards.
- If behind at T6, return strength and verdict from the workflow result instead of adding the column. Never cut T0, T1, T3, T5 or T7.
