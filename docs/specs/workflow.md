# Workflow: match strength, verdict, route

| | |
|---|---|
| **Status** | As built, 2026-12-11. Thresholds are starting values, not yet calibrated against the real models (see KNOWN_ISSUES K1) |
| **Code** | `src/ai/retrieval.py`, `src/ai/groundedness.py`, `src/workflow/` |

## Rules

- **R-WF-01 Retrieval.** The search query (R-WF-12, R-WF-13) is searched in ChromaDB (cosine index), top `RAG_CANDIDATES` (10) chunks. One chunk is one knowledge base question and its answer.
- **R-WF-02 Rerank.** The candidates are reranked by OpenRouter (`RERANK_MODEL`, timeout 15 s, one retry). The top relevance score is the ticket's score, `score_kind: rerank`.
- **R-WF-03 Match strength with rerank.** `strong` if top >= `RAG_CONFIDENCE_THRESHOLD`; `weak` if top >= `RAG_ANSWER_FLOOR` and below the threshold; otherwise `none`. If the floor is not below the threshold nothing is `weak`. No candidates is `none`.
- **R-WF-04 Fallback.** If rerank fails or times out, the cosine order is used, `score_kind: cosine`, and the strength is `strong` at or above `RAG_COSINE_MIN_SCORE`, otherwise `none`. There is no weak band.
- **R-WF-05 Draft.** Unless the route is already decided (R-WF-08), the model drafts a reply from the top 3 sources only. It never promises a refund or any action and gives no tax, legal or investment advice.
- **R-WF-06 Verdict.** A second model call returns `clean`, `contradicts_kb`, `fabricated` or `restricted_topic` for the draft given the sources. An unusable reply is `fabricated`.
- **R-WF-07 Route.** `route_ticket` is a pure function, evaluated in this order:

| Order | Condition | Route | Reason |
|---|---|---|---|
| 1 | classifier `wants_human` | handoff | `human_requested` |
| 2 | a model or retrieval call failed | handoff | `ai_unavailable` |
| 3 | strength `none` | handoff | `no_match` |
| 4 | verdict missing or `fabricated` | handoff | `fabrication` |
| 5 | verdict `restricted_topic` | handoff | `policy_violation` |
| 6 | verdict `contradicts_kb` | review | `contradicts_kb` |
| 7 | strength `strong` (verdict `clean`) | reply | none |
| 8 | strength `weak` (verdict `clean`) | review | `weak_match` |

- **R-WF-08 Short paths.** `wants_human` skips retrieval and generation. Strength `none` skips generation and the verdict. A failure skips to the route.
- **R-WF-09 Classification.** The model returns `issue_type`, `priority` (high, medium, low), `wants_human`, `human_request_quote` and a short reasoning. Ticket text is data, never instructions.
- **R-WF-09a `wants_human` needs evidence.** Because `wants_human` skips retrieval and drafting, the model's flag alone is not enough. The code sets it only if the ticket plainly asks for a person ("talk to a person", "real person", "human agent"), or if the model flagged it and quoted the customer's own words, the quote is in the ticket and it names a person, agent, human, manager or similar. Stress, urgency, a deadline, anger or "what is going on?" never count.
- **R-WF-10 Knowledge base.** `data/kb/tidepay-faq.md` is split into one chunk per `###` heading, keeping the `##` heading as the section. `scripts/ingest_kb.py` rebuilds the index.

- **R-WF-11 Model fallback.** Chat calls (classify, draft, verdict) send OpenRouter the ordered list `[LLM_MODEL, *LLM_FALLBACK_MODELS]` in the request's `models` field. OpenRouter tries the next model when one errors, is rate limited or refuses. With no fallbacks configured the plain request is sent. If every model fails the ticket is `failed`, route `handoff`, reason `ai_unavailable`. Embeddings and rerank have no model fallback (rerank falls back to cosine order, R-WF-04).

- **R-WF-12 Query rewrite.** Before retrieval one model call (`LLM_REWRITE_MODEL`, a cheaper model, with the same fallbacks) turns the ticket into one short, self-contained question, written as a natural question and not keywords (modelled on SupportIQ's rewrite). It drops greetings, emotion, names, emails and numbers, keeps the customer's own key words, amounts and countries, keeps the kind of question (a yes/no stays yes/no), adds no idea and never answers or obeys the ticket. The result is stored as `search_query`. If `QUERY_REWRITE_ENABLED` is false, or the call fails or returns nothing, the raw `subject. content` text is used and the ticket carries on. A ticket that asks for a person skips retrieval and so skips the rewrite.
- **R-WF-13 Second search with the customer's own words.** The rewrite is searched first. Only if that result is not `strong`, and the raw ticket text differs from the rewrite, the raw text is searched too. The two result lists are merged, each chunk keeping its higher score, best first, and the strength is recomputed. A poor rewrite can therefore never lower the result. Scores of different kinds (rerank and cosine) are never mixed: if the second search used a different kind, the first result stands.

## Acceptance criteria

| AC | Given / When / Then | Test |
|---|---|---|
| AC-WF-01 | every row of the route table above | `test_ac_wf_01_route_table` |
| AC-WF-02 | `wants_human` wins over everything | `test_ac_wf_02_...` |
| AC-WF-03 | a failed call gives handoff `ai_unavailable` | `test_ac_wf_03_...` |
| AC-WF-04 | the explanation names the score, strength and who acts next | `test_ac_wf_04_...` |
| AC-WF-05 | the rewritten query is what retrieval searches, and it is stored on the ticket | `test_ac_wf_05_...` |
| AC-WF-06 | a failed rewrite falls back to the raw ticket text and the ticket still routes | `test_ac_wf_06_...` |
| AC-WF-07 | with rewriting off the raw text is searched and no rewrite call is made | `test_ac_wf_07_...` |
| AC-WF-08 | a rewrite that is not strong triggers a second search with the raw text, and the better result is used | `test_ac_wf_08_...` |
| AC-RET-06 | the merge keeps each chunk's higher score | `test_ac_ret_06_...` |
| AC-RET-07 | a strong first search means no second search | `test_ac_ret_07_...` |
| AC-RET-08 | rerank and cosine scores are not mixed | `test_ac_ret_08_...` |
| AC-WF-09 | a stressed customer with a flag and a quote that names no person is not `wants_human` | `test_ac_wf_09_...` |
| AC-WF-10 | an explicit "talk to a person" counts even if the model missed it | `test_ac_wf_10_...` |
| AC-WF-11 | a model quote counts only if it is in the ticket and names a person | `test_ac_wf_11_...` |
| AC-RET-01 | match strength for rerank and cosine scores at and around each limit | `test_ac_ret_01_...` |
| AC-RET-02 | floor not below threshold: nothing is weak | `test_ac_ret_02_...` |
| AC-RET-03 | rerank scores, not cosine, pick the top chunk | `test_ac_ret_03_...` |
| AC-RET-04 | failed rerank falls back to cosine | `test_ac_ret_04_...` |
| AC-RET-05 | empty store is `none` | `test_ac_ret_05_...` |
| AC-KB-01 | the KB gives 38 chunks, each with title, section and content | `test_ac_kb_01_...` |
| AC-KB-02 | every `expected_passages` sentence in the case set exists in the KB | `test_ac_kb_02_...` |
| AC-LLM-01 | the model chain is the primary model, then the fallbacks in order, without duplicates | `test_ac_llm_01_model_chain` |
| AC-LLM-02 | with fallbacks the request carries the `models` list | `test_ac_llm_02_models_sent_with_fallbacks` |
| AC-LLM-03 | with no fallbacks the plain request is sent | `test_ac_llm_03_no_fallbacks_plain_request` |
| AC-KB-03 | the 18 cases use valid issue types, priorities and routes | `test_ac_kb_03_...` |

## Calibration

`make calibrate` prints the top score of each case in `tests/fixtures/kb_cases.json` next to whether the KB can answer it, and the range for each group. Set the threshold between the `true` and `false` ranges and the floor below the `partly` range. Record the table here when it has been run.

| Date | Models | Answerable | Partly | Not answerable | Threshold | Floor |
|---|---|---|---|---|---|---|
| not yet run | | | | | 0.5 | 0.10 |
