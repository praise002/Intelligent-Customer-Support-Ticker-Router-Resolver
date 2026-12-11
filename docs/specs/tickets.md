# Tickets

| | |
|---|---|
| **Status** | As built, 2026-12-11 |
| **Code** | `src/tickets/`, `src/core/` |

## Rules

- **R-TKT-01** `POST /api/v1/tickets` takes `subject` (3 to 200 chars), `content` (10 to 5000), `email`, optional `name`. It stores the ticket and returns 201 with `status: pending`. It does not route the ticket.
- **R-TKT-02** The input checks (guardrails spec) run first. An unsafe ticket is stored with `status: blocked`, `route: blocked` and its category, is not queued, and still returns 201.
- **R-TKT-03** A safe ticket is queued on the `classification` queue after the commit.
- **R-TKT-04** The classification task stores `issue_type`, `priority` and `wants_human`, then queues `process_ticket` on the `processing` queue with a priority weight: high 10, medium 5, low 1.
- **R-TKT-05** The processing task runs the workflow and stores `route`, `reason`, `match_strength`, `top_score`, `score_kind`, `verdict`, `sources` (top 3), `draft_response`, and sets `status: completed`.
- **R-TKT-06** After 3 retries a failed task sets `status: failed`, `route: handoff`, `reason: ai_unavailable` and stores the exception class name.
- **R-TKT-02a** A ticket the pattern rules let through can still be blocked by the model input check in the worker (guardrails R-GRD-05). Its status then goes `pending`, `processing`, `blocked`.
- **R-TKT-03a** Statuses: `pending` (stored and queued, no worker yet), `processing` (a worker has picked it up, set when classification starts), `completed`, `failed`, `blocked`. A ticket is `processing` while classification, retrieval, drafting and the verdict run.
- **R-TKT-07** `recover_pending_tickets` runs every 30 minutes and re-queues tickets that are `pending` or `processing` and have had no update for over 30 minutes (measured from `updated_at`, not from creation). A ticket a worker is actively handling is not touched.
- **R-TKT-07a** The classification task claims the ticket with one atomic update that records its Celery task id in `claimed_by`. It does nothing, and makes no model calls, if the ticket is already `completed`, `failed` or `blocked`, or if a different task holds it and has updated it within the last 30 minutes. A retry of the same task (same task id) is allowed back in. A holder idle for over 30 minutes can be taken over.
- **R-TKT-08** `GET /tickets/{id}` returns the ticket, including `explanation`, one sentence built from the route, reason, strength and score. Unknown id: 404.
- **R-TKT-09** `GET /tickets` is newest first with `route`, `status`, `limit` (1 to 100) and `offset`, and returns `meta.total`.
- **R-TKT-10** Success shape `{status, message, data}`; errors `{status: "failure", message, err_code}`; validation errors are 422 in the same shape.
- **R-TKT-11** Ticket text and emails are never logged.

## Acceptance criteria

| AC | Given / When / Then | Test |
|---|---|---|
| AC-TKT-01 | strong match, clean verdict -> route `reply`, no reason, sources and draft stored, explanation says grounded | `test_ac_tkt_01_...` |
| AC-TKT-02 | weak match, clean verdict -> `review`, reason `weak_match` | `test_ac_tkt_02_...` |
| AC-TKT-03 | no match -> `handoff`, `no_match`, no draft, the answer model is not called | `test_ac_tkt_03_...` |
| AC-TKT-04 | fabricated verdict -> `handoff`, `fabrication`, draft kept | `test_ac_tkt_04_...` |
| AC-TKT-05 | customer asks for a person -> `handoff`, `human_requested`, retrieval skipped | `test_ac_tkt_05_...` |
| AC-TKT-06 | the answer call fails -> `handoff`, `ai_unavailable` | `test_ac_tkt_06_...` |
| AC-TKT-07 | injection text -> `blocked`, category `injection`, nothing queued | `test_ac_tkt_07_...` |
| AC-TKT-08 | unknown id -> 404 failure shape | `test_ac_tkt_08_...` |
| AC-TKT-09 | invalid body -> 422 failure shape | `test_ac_tkt_09_...` |
| AC-TKT-11 | a worker starting a ticket sets `processing`; finishing sets `completed` | `test_ac_tkt_11_...` |
| AC-TKT-12 | recovery returns `pending` and `processing` tickets idle over 30 minutes, and skips recent and finished ones | `test_ac_tkt_12_...` |
| AC-TKT-13 | classifying an already completed ticket is skipped and calls no model | `test_ac_tkt_13_...` |
| AC-TKT-14 | a second task cannot claim a ticket a first task holds, the first task (a retry) can, and a holder idle for 30 minutes can be taken over | `test_ac_tkt_14_...` |
| AC-TKT-10 | list filtered by route returns only that route, with totals | `test_ac_tkt_10_...` |
