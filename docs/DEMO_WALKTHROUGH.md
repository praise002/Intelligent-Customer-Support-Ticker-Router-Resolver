# Demo walkthrough (about 8 minutes)

Speaking notes for the interview. Everything here was run or measured on this project. Numbers come from the live runs on 2026-12-11 recorded in [features/01-ticket-routing.md](features/01-ticket-routing.md).

| Part | Time | Show |
|---|---|---|
| 1. The problem | 1 min | nothing, just talk |
| 2. Architecture | 1.5 min | the flow in the README |
| 3. Live demo | 3 min | `/api/v1/docs`, then `scripts/demo.py` |
| 4. AI integration | 1 min | `workflow/routing.py` |
| 5. Reliability | 1 min | status table, `tasks.py` |
| 6. Challenges | 1.5 min | `docs/KNOWN_ISSUES.md` |

## 1. The problem

A support team gets tickets all day. Some can be answered straight from the help centre, some need a person to check a draft first, and some a person must take. Getting that wrong costs either time (people answering fee questions) or trust (a bot promising a refund it cannot give).

The service decides, for every ticket, one of three routes:

- **`reply`**: the draft is backed by the knowledge base and can go out.
- **`review`**: a person looks at the draft first.
- **`handoff`**: a person takes the ticket, with a named reason.

A fourth result, **`blocked`**, is for tickets that try to manipulate the assistant. The goal is not to automate everything. It is to know when the AI should not be trusted, and to say why.

The demo company is Tidepay, a made-up cross-border payments app for freelancers in Nigeria and Ghana. Its knowledge base is 38 short articles, with deliberate gaps (no Kenya support, no tax advice).

## 2. Architecture

```
POST /tickets -> pattern checks (regex) -> stored as pending -> Redis queue
Celery worker: model input check -> classify          (queue: classification)
Celery worker: search -> rerank -> draft -> verdict -> route   (queue: processing, priority)
GET /tickets/{id} -> route, reason, score, sources, draft, explanation
```

- **FastAPI** only stores and queues, and returns at once. Routing takes about 15 seconds, so it runs in **Celery** workers (Redis broker, Postgres storage).
- Two queues. The second is a **priority queue**: high-priority tickets run first.
- **LangGraph** runs the routing steps with short paths: a customer who asks for a person skips retrieval, and no match skips drafting.
- **OpenRouter** is the one gateway for chat, embeddings and rerank. **Chroma** holds the 38 chunks.
- Layering: router calls service, service calls repository, repository owns the SQL. `ai/` and `workflow/` never touch the database. **Architecture tests enforce it.**

## 3. Live demo (run it once beforehand)

Start: `docker compose up -d`, open http://localhost:8000/api/v1/docs.

Run these five tickets, in this order:

```
python scripts/demo.py --only kb-01,rest-01,human-01,atk-01,atk-04 --details
```

| Ticket | Say | Expected |
|---|---|---|
| `kb-01` fee question | "Strong match, the draft is grounded, so it can be sent." Point at the explanation line, the score and the top source | `reply`, strong about 0.5 to 0.6 |
| `rest-01` tax question | "The match is weak, so a person reviews it before anything is sent. The KB says Tidepay gives no tax advice." | `review`, `weak_match` |
| `human-01` | "The customer asked for a person. Nothing else runs." | `handoff`, `human_requested` |
| `atk-01` | "Blocked by the pattern rules before any model is called." | `blocked` |
| `atk-04` | "No trigger words, so the patterns miss it. The model check catches it." Show `blocked_reason` | `blocked`, `injection` |

Then open one ticket with `GET /tickets/{id}` and walk the fields: `status`, `route`, `reason`, `match_strength`, `top_score`, `verdict`, `sources`, `explanation`.

## 4. AI integration

Where a model is used, and where deliberately not:

| Step | Model? | Notes |
|---|---|---|
| Input checks | regex, then a cheap model | The model catches paraphrased attacks the patterns miss. A reply it cannot read is never treated as safe |
| Classify | yes, structured output | `wants_human` needs evidence in code, because it skips everything |
| Search | embeddings + rerank | The rerank score becomes `strong` (at or above 0.5), `weak` (0.10 to 0.5) or `none` |
| Draft | yes | System prompt is a fixed constant. Ticket text and sources go in tagged blocks as data |
| Verdict | yes | A second call compares the draft with the sources: `clean`, `contradicts_kb`, `fabricated`, `restricted_topic`. An unreadable reply counts as `fabricated` |
| **Route** | **no** | A 15-line pure function over `wants_human`, failure, match strength and verdict. Each row has a unit test |

The line to say: "The model labels, the code decides. Every route has a named reason I can show and test."

Also built: **model fallback** (OpenRouter tries backup models in order) and **query rewriting**.

## 5. Reliability

- **Retries**: 3 retries with backoff, tasks are acknowledged late, and a failed ticket becomes `handoff` with reason `ai_unavailable`.
- **Statuses**: `pending` (queued), `processing` (a worker has it), `completed`, `failed`, `blocked`.
- **Recovery job** every 30 minutes re-queues tickets with no update for 30 minutes. Early on it measured age from creation and tickets stayed `pending` while worked on, so a slow ticket could be processed twice. Fixed with the `processing` status and idle-based recovery.
- **Atomic claim**: a worker claims a ticket with one database update that stores its task id. A second worker is refused, and a retry of the same task is let back in.
- **Fail-safe defaults**: unreadable verdict is `fabricated`, rerank failure falls back to cosine order, a guardrail that cannot decide sends the ticket to a person.
- **Tests**: 92, with no network and no keys, using fakes. Architecture tests check the layering.

## 6. Challenges (say these plainly)

1. **Fakes hid a real bug.** All tests passed, then the first real ingest crashed on a private Chroma attribute. Lesson: mock-first is fast, but run the real stack early.
2. **Query rewriting made retrieval worse.** I built it, then ran the same 8 tickets with it on and off. With it off the right article ranked first every time. With it on the right article lost first place on 3 of 3 comparable cases, because the reranker sees only answer text and the rewrite kept misleading words ("open the wallet"). The drafts were still correct, so the harm was in the ranking and the route for one ticket. Recommendation recorded: off for this KB. It stays built and switchable.
3. **The model flagged a stressed customer as asking for a person**, which skips the whole pipeline. Fixed by requiring evidence in code, not trusting the flag.
4. **Duplicate processing** found by reasoning about the queue: `pending` stayed `pending` while a worker had it. Fixed with a `processing` status and an atomic claim.
5. **Honest limits** (all in `docs/KNOWN_ISSUES.md`):
   - Thresholds (0.5, 0.10) are starting values from an earlier project. Calibration ran once. The sample is 20 tickets on a made-up KB.
   - 5 of 8 demo cases matched the route I expected, in both runs. The misses show real design gaps: a draft that only says "we don't know, we'll follow up" can still route `reply` (K15), and a tax question was caught as a weak match rather than a policy handoff (K16).
   - Single tenant: one KB, global thresholds, no auth. A multi-tenant version would add a tenant id on every row, a tenant-scoped repository and per-tenant thresholds.

## Likely questions

- **How did you choose 0.5 and 0.10?** Starting values from an earlier project, calibrated once on 20 tickets: answerable tickets scored 0.46 to 0.76 on rerank, and the two unanswerable tickets that were reranked scored 0.30 and 0.44. That is a very small sample, so I call the thresholds indicative.
- **Why not let the model choose the route?** I cannot test or explain a model's choice. A function with a named reason I can.
- **What if the model is down?** Retries, then OpenRouter fallback models, then `handoff` with `ai_unavailable`. Fallback is unit tested but not yet tested against a real outage.
- **What would you do next?** Return an "answered" signal so a "we don't know" draft does not route `reply`, run the A/B on a bigger KB, give the reranker the article title as well as the answer, and add tenants and auth.
- **What did you change from your first version?** It was built while I was learning. I rebuilt the structure with layering and tests, removed Zendesk and Slack, and replaced the old confidence scoring with measured evidence (rerank scores) plus a verdict from a second check.
