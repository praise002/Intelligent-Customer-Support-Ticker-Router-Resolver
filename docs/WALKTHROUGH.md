# Walkthrough 

Everything here was run or measured on this project. Numbers come from the live runs recorded in [features/01-ticket-routing.md](features/01-ticket-routing.md).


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

## 3. Live demo 

Start: `docker compose up -d`, open http://localhost:8000/api/v1/docs.

Run these five tickets, in this order:

```
python scripts/demo.py --only kb-01,rest-01,human-01,atk-01,atk-04 --details
```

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

Also built: **model fallback** (OpenRouter tries backup models in order) and **query rewriting**.

## 5. Reliability

- **Retries**: 3 retries with backoff, tasks are acknowledged late, and a failed ticket becomes `handoff` with reason `ai_unavailable`.
- **Statuses**: `pending` (queued), `processing` (a worker has it), `completed`, `failed`, `blocked`.
- **Recovery job** every 30 minutes re-queues tickets with no update for 30 minutes. Early on it measured age from creation and tickets stayed `pending` while worked on, so a slow ticket could be processed twice. Fixed with the `processing` status and idle-based recovery.
- **Atomic claim**: a worker claims a ticket with one database update that stores its task id. A second worker is refused, and a retry of the same task is let back in.
- **Fail-safe defaults**: unreadable verdict is `fabricated`, rerank failure falls back to cosine order, a guardrail that cannot decide sends the ticket to a person.
- **Tests**: 92, with no network and no keys, using fakes. Architecture tests check the layering.

## 6. Challenges 

1. **Fakes hid a real bug.** All tests passed, then the first real ingest crashed on a private Chroma attribute. Lesson: mock-first is fast, but run the real stack early.
2. **Query rewriting made retrieval worse.** I built it, then ran the same 8 tickets with it on and off. With it off the right article ranked first every time. With it on the right article lost first place on 3 of 3 comparable cases, because the reranker sees only answer text and the rewrite kept misleading words ("open the wallet"). The drafts were still correct, so the harm was in the ranking and the route for one ticket. Recommendation recorded: off for this KB. It stays built and switchable.
3. **The model flagged a stressed customer as asking for a person**, which skips the whole pipeline. Fixed by requiring evidence in code, not trusting the flag.
4. **Duplicate processing** found by reasoning about the queue: `pending` stayed `pending` while a worker had it. Fixed with a `processing` status and an atomic claim.
5. **Honest limits** (all in `docs/KNOWN_ISSUES.md`):
   - Thresholds (0.5, 0.10) are starting values. The sample is 20 tickets on a made-up KB.
   - 5 of 8 demo cases matched the route I expected, in both runs. The misses show real design gaps: a draft that only says "we don't know, we'll follow up" can still route `reply` (K15), and a tax question was caught as a weak match rather than a policy handoff (K16).
   - Single tenant: one KB, global thresholds, no auth. A multi-tenant version would add a tenant id on every row, a tenant-scoped repository and per-tenant thresholds.

