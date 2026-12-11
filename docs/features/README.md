# Features

Narrative companion: [01-ticket-routing.md](01-ticket-routing.md) tells the whole story. The table below maps each feature to its spec.

| Feature | What it does | Spec |
|---|---|---|
| Ticket intake | Store a ticket, run the input checks, queue it | [tickets](../specs/tickets.md) |
| Classification | Issue type, priority, whether the customer wants a person | [workflow](../specs/workflow.md) R-WF-09 |
| Evidence-based routing | Match strength from rerank scores, groundedness verdict, a pure route function with a named reason | [workflow](../specs/workflow.md) |
| Model fallback | Chat calls name backup models, and OpenRouter tries them in order | [workflow](../specs/workflow.md) R-WF-11 |
| Priority queue | High-priority tickets are processed first | [tickets](../specs/tickets.md) R-TKT-04 |
| Recovery | Tickets stuck in `pending` are re-queued every 30 minutes | [tickets](../specs/tickets.md) R-TKT-07 |
