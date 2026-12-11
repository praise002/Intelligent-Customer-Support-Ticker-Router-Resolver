# Ticket routing

A narrative companion to [workflow](../specs/workflow.md) and [tickets](../specs/tickets.md). The specs are the contract. This page tells the story and the reasoning. If the two disagree, the spec wins.

## What it does

A customer submits a ticket. The service decides what happens to it:

| Route | Meaning | Stored reason |
|---|---|---|
| `reply` | The draft answer is supported by the knowledge base and can go out as written | none |
| `review` | A person should look at the draft first | `weak_match`, `contradicts_kb` |
| `handoff` | No usable draft. A person takes the ticket | `no_match`, `fabrication`, `policy_violation`, `human_requested`, `ai_unavailable` |
| `blocked` | The input checks rejected it. Nothing else runs | the block category |

`blocked` is a result of the input checks. It is not a routing choice.

## The flow

1. `POST /api/v1/tickets` validates and checks the text (injection, jailbreak, spam). An unsafe ticket is stored as `blocked` and stops. A safe one is stored as `pending` and queued. The call returns at once.
2. A Celery worker on the `classification` queue classifies it: issue type, priority, and whether the customer asked for a person.
3. The ticket moves to the `processing` queue, a priority queue where `high` tickets run before `low` ones.
4. The worker searches the knowledge base in Chroma, reranks the top 10 chunks through OpenRouter, and turns the best score into a match strength.
5. The model drafts a reply from the top chunks. It may call the KYC status tool.
6. A second model call checks the draft against the chunks and returns a verdict.
7. `route_ticket` picks the route from the strength, the verdict and the flags. The result is stored on the ticket.
8. `GET /api/v1/tickets/{id}` returns the route, the reason, the strength, the score, the verdict, the sources and the draft.

A ticket where the customer asked for a person skips retrieval and drafting. A ticket with no match skips drafting and the verdict.

## Why it is built this way

- **The model never picks the route.** It labels inputs (issue type, draft, verdict). A pure function decides. Each routing row has a unit test, and every non-reply route carries a named reason you can show.
- **Evidence, not a self-score.** The first version asked the model for a confidence and blended it with similarity. The model graded its own answer. Match strength now comes from rerank scores, and a separate check tests the draft against the sources.
- **Fail safe.** An unparseable verdict counts as `fabricated`. A failed model call is `ai_unavailable`. Both go to `handoff`.
- **Background work.** Rerank and two model calls take seconds, so the API only stores and queues.
- **Layering.** Router, service, repository. `ai/` and `workflow/` never touch the database. Architecture tests enforce it.

## What is built

| Area | Where |
|---|---|
| API (4 endpoints, standard response shape) | `src/tickets/router.py`, `src/core/` |
| Intake, queue, recovery job | `src/tickets/service.py`, `tasks.py`, `celery_config.py` |
| Input checks | `src/ai/guardrails/` |
| Classifier, retrieval, groundedness | `src/ai/` |
| Routing function | `src/workflow/routing.py` |
| OpenRouter chat, embeddings, rerank, Chroma | `src/providers/` |
| KYC status tool (mock data) | `src/tools/kyc_status.py` |
| Test KB (38 articles) and 20 cases | `data/kb/halcyon-pay-faq.md`, `tests/fixtures/kb_cases.json` |
| Ingest, calibrate, demo scripts | `scripts/` |
| Tests (65, no network, no keys) | `tests/` |

## Not done

- **Threshold calibration.** `0.5 / 0.10 / 0.35` are starting values. `make calibrate` has run once on the real models. The thresholds are not yet set from it. See K1.
- **Expected routes** in `kb_cases.json` are hypotheses until a full demo run. See K3. The two `partial` cases score as strong matches, so only the groundedness check can send them to `review`.
- **A full `make demo`** with real models has not been run.
- **Single tenant.** One knowledge base, global thresholds, no auth. See K6.

## Demo order

1. A KB question that routes to `reply`.
2. A partial question that routes to `review`, showing the reason.
3. A question outside the KB that routes to `handoff`.
4. A request for a person that routes to `handoff`.
5. A prompt-injection ticket that is `blocked` before any model call.
6. A KYC status question that uses the tool.

`make demo-short` runs a six-ticket version of this.
