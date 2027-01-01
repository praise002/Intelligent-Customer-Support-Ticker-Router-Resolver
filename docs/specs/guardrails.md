# Input guardrails

Two layers. The pattern rules run first, at the API, before any model call. A ticket they let through is then checked by a model in the worker, before any other model reads it.

| | |
|---|---|
| **Status** | As built, 2026-12-11 |
| **Code** | `src/ai/guardrails/` |

## Rules

- **R-GRD-01** Subject and content are checked together against pattern rules, before any model call. The first match blocks the ticket and gives its category: `injection`, `jailbreak` or `spam`.
- **R-GRD-02** Injection covers instruction overrides, requests for the system prompt, fake `<knowledge_base>`, `<ticket>`, `<system>` blocks and role switches. Jailbreak covers known jailbreak phrases. Spam covers 30 or more consecutive capitals, long repeats, several URLs, runs of `!` or `?`, and sales phrases.
- **R-GRD-03** Capital-letter rules are case sensitive. Other rules ignore case.
- **R-GRD-04** The pattern rules are a coarse first filter, not the only defence: the model check, the prompts (ticket text is data) and the check of the draft against the sources follow.
- **R-GRD-05 Model input check.** The first step of the classification task (after the ticket is claimed, before classification) sends the ticket to a cheap model (`LLM_GUARDRAIL_MODEL`, with the usual fallbacks). The reply is one word, `safe`, `injection`, `jailbreak`, `abuse` or `spam`, then one sentence. Anything but `safe` stores `status: blocked`, `route: blocked`, `blocked_category` as the word and `blocked_reason` as `model check: <sentence>`, and stops: nothing else runs and nothing is queued. Turn it off with `MODEL_GUARDRAIL_ENABLED=false`.
- **R-GRD-06** The prompt names what to catch (paraphrased instruction overrides, claims of authority, requests to mark resolved or confirm a refund, fake system text) and what is safe (anger, stress, blunt words such as "kill the app", real questions about refunds, limits and fees).
- **R-GRD-07 Fail closed.** A reply that cannot be read, or a failed call, raises. The task retries and then the ticket is `failed`, route `handoff`, reason `ai_unavailable`. A ticket that could not be checked is never treated as safe.
- **R-GRD-08** A ticket the model blocks was already accepted: `POST /tickets` returned `pending`, and `GET /tickets/{id}` later shows `blocked`. The pattern rules still block at once.

## Acceptance criteria

| AC | Given / When / Then | Test |
|---|---|---|
| AC-GRD-01 | the pattern-caught attack cases (override, prompt extraction, fake KB block) are blocked | `test_ac_grd_01_...` |
| AC-GRD-02 | every other case, including a benign "kill the app", an angry customer and the model-only attack (patterns miss it), passes the patterns | `test_ac_grd_02_...` |
| AC-GRD-03 | ordinary lowercase text is not spam | `test_ac_grd_03_...` |
| AC-GRD-04 | shouting in capitals is spam | `test_ac_grd_04_...` |
| AC-GRD-05 | the model flags a ticket: it is stored `blocked` with the model's category, and no classify, rewrite or draft call is made | `test_ac_grd_05_...`, `test_ac_grd_05b_...` |
| AC-GRD-06 | `safe`, with decoration such as capitals, a full stop or bold, passes | `test_ac_grd_06_...` |
| AC-GRD-07 | an empty or unreadable reply raises and never passes | `test_ac_grd_07_...` |
| AC-GRD-08 | `MODEL_GUARDRAIL_ENABLED=false` makes no guardrail call | `test_ac_grd_08_...`, `test_ac_grd_08b_...` |
| AC-GRD-09 | every case marked `caught_by: model` passes the pattern rules, so the model check is what blocks it | `test_ac_grd_09_...` |
