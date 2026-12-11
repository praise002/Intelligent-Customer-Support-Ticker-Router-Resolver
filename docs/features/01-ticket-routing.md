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
4. The worker searches the knowledge base in Chroma, which returns the 10 closest chunks. OpenRouter reranks those 10, and the best score becomes the match strength. Only the top 3 chunks after reranking go to the drafting model and are returned as `sources`.
5. The model drafts a reply from the top 3 chunks. It may call the KYC status tool (see below).
6. A second model call checks the draft against the chunks and returns a verdict.
7. `route_ticket` picks the route from the strength, the verdict and the flags. The result is stored on the ticket.
8. `GET /api/v1/tickets/{id}` returns the route, the reason, the strength, the score, the verdict, the sources and the draft.

A ticket where the customer asked for a person skips retrieval and drafting. A ticket with no match skips drafting and the verdict.

## Example: request and response

The values below are illustrative. Real scores depend on the models.

**1. Submit.** `POST /api/v1/tickets`

```json
{
  "subject": "Withdrawal fee to GTBank",
  "content": "How much do I pay when I withdraw 250,000 naira to my Nigerian bank account?",
  "email": "tola.adebayo@example.com",
  "name": "Tola Adebayo"
}
```

Response `201`. The routing fields are still empty because the worker has not run yet:

```json
{
  "status": "success",
  "message": "Ticket queued for routing",
  "data": {
    "id": "3f6c0a52-8d1e-4b7a-9c55-2a1e6f0b7d11",
    "subject": "Withdrawal fee to GTBank",
    "status": "pending",
    "route": null,
    "reason": null,
    "match_strength": null,
    "verdict": null,
    "draft_response": null
  }
}
```

**2. Fetch the result.** `GET /api/v1/tickets/3f6c0a52-8d1e-4b7a-9c55-2a1e6f0b7d11` a few seconds later:

```json
{
  "status": "success",
  "message": "",
  "data": {
    "id": "3f6c0a52-8d1e-4b7a-9c55-2a1e6f0b7d11",
    "status": "completed",
    "issue_type": "billing",
    "priority": "medium",
    "route": "reply",
    "reason": null,
    "match_strength": "strong",
    "top_score": 0.60,
    "score_kind": "rerank",
    "verdict": "clean",
    "sources": [
      { "title": "What does Halcyon Pay charge?", "section": "Fees", "score": 0.60, "snippet": "..." }
    ],
    "draft_response": "Hi Tola, ...",
    "explanation": "Top match 0.60 is strong and the draft is grounded, so the draft can be sent to the customer."
  }
}
```

A ticket that lands on `review` has the same shape, with `route: "review"`, a `reason` such as `weak_match`, and an `explanation` such as "Top match 0.44 is weak; the best match is only partial, so a person reviews the draft before it is sent." The customer-facing rule is the same for every route: the draft is stored, and nothing is sent anywhere.

## Example: the KYC status tool

A customer writes: "I uploaded my passport and a utility bill two days ago and it still says pending. What is happening with my verification?" from `ada.nnamdi@yahoo.com`.

1. The drafting model sees the question, the customer's email and the top 3 chunks. The answer prompt tells it to use `check_kyc_status` for verification-status questions.
2. The model asks to call `check_kyc_status(email="ada.nnamdi@yahoo.com")`. At most 2 calls are allowed per ticket.
3. The tool is a plain function over mock records (a stand-in for a verification provider). It returns:

   ```json
   {
     "status": "pending_review",
     "last_updated": "2026-03-19T10:15:00Z",
     "notes": "Passport and utility bill received. Waiting for a person to check them."
   }
   ```

   An email with no record returns `{"error": "No verification record found for nobody@example.com."}`.
4. The model writes the draft using that result and the KB article that explains `pending_review`.
5. The groundedness check receives the sources and the tool result, so a draft that repeats the tool's status is not flagged as invented.

Mock records exist for `ada.nnamdi@yahoo.com` (`pending_review`), `chidi.okafor@gmail.com` (`approved`) and `blessing.trade@gmail.com` (`declined`).

## Why it is built this way

- **The model never picks the route.** It labels inputs (issue type, draft, verdict). A pure function decides. Each routing row has a unit test, and every non-reply route carries a named reason you can show.
- **Evidence, not a self-score.** Match strength comes from rerank scores, and a separate check tests the draft against the sources.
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
