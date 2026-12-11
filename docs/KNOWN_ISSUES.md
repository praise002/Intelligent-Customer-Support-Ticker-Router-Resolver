# Known issues and accepted limits

| ID | Issue | Impact | Status |
|---|---|---|---|
| K1 | **Thresholds are not calibrated.** 0.5 / 0.10 / 0.35 are starting values from a related project. They need `make calibrate` with a real OpenRouter key and the final embedding and rerank models | Routes of borderline tickets can differ from the expectations in `kb_cases.json` | Open. Run `make ingest && make calibrate`, then record the table in `specs/workflow.md` |
| K2 | **OpenRouter rerank has not been called from this project.** The request follows the Cohere-style rerank endpoint (`POST /rerank` with `model`, `query`, `documents`) but was written without a live key | If the endpoint or model id differs, every ticket falls back to cosine and no ticket can be `weak` | Open. `make calibrate` prints `kind` per ticket; `rerank` means it works |
| K3 | **Expected routes in `kb_cases.json` are hypotheses.** No full model run has happened yet | `make demo` may show differences | Open |
| K4 | Calibration set is 20 tickets on a 38-article made-up KB | Thresholds are indicative only | Accepted for the demo |
| K5 | **An unusable groundedness reply, including a provider outage on that call, becomes `fabrication`** rather than `ai_unavailable` | The reason is less precise in that case; the route (`handoff`) is the same | Accepted |
| K6 | No authentication on any endpoint, and no rate limit | Anyone who can reach the API can submit and read tickets | Out of scope for the demo |
| K7 | KYC tool uses mock records for three emails | Only those emails return a status | Accepted, demo data |
| K8 | **Migration `f700abe46dbd` was edited** to create its enum type first (it failed on any fresh database). This breaks the rule never to edit a revision. The following revision `a1b2c3d4e5f6` drops the old tables and rebuilds `ticket`, so existing demo rows are lost and the downgrade is not supported | Fresh databases migrate; old data is not kept | Accepted |
| K9 | Chroma index is a local directory (`CHROMA_DIR`), shared by API and worker through a Docker volume | Not suited to several hosts | Accepted |
| K10 | The guardrails are regex patterns and miss paraphrased attacks | Some injections reach the model; the prompts and the groundedness check are the second line | Accepted |
| K11 | **The drafting model called the KYC tool on a fee question and promised a follow-up.** Live run on `kb-01` (2026-12-11): the answer was correct (₦300) but the draft added "no verification record found... a team member will follow up". The groundedness check marked it `clean` | A reply can carry an irrelevant tool result and an action the service never promised. The route is still right | Open. Fix: tighten the answer prompt (use the tool only when the question is about verification) and have the groundedness prompt flag promised actions |
| K12 | **No model fallback.** A chat or embedding failure retries once, then the ticket becomes `failed` with route `handoff`, reason `ai_unavailable`. Only rerank has a fallback (cosine order) | One provider outage stops routing for new tickets; recovery re-queues stuck ones | Accepted for the demo |
