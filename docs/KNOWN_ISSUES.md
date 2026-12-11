# Known issues and accepted limits

| ID | Issue | Impact | Status |
|---|---|---|---|
| K1 | **Thresholds are not calibrated.** 0.5 / 0.10 / 0.35 are starting values from a related project. They need `make calibrate` with a real OpenRouter key and the final embedding and rerank models | Routes of borderline tickets can differ from the expectations in `kb_cases.json` | Open. Run `make ingest && make calibrate`, then record the table in `specs/workflow.md` |
| K2 | **OpenRouter rerank works on the project key, but 4 of 17 calls timed out at the old 5 s limit** (2026-12-11). The limit is now 15 s with one retry, and has not been re-measured | A slow call still falls back to cosine for that ticket | Open. `make calibrate` prints `kind` per ticket |
| K3 | **Expected routes in `kb_cases.json` are hypotheses.** No full model run has happened yet | `make demo` may show differences | Open |
| K4 | Calibration set is 18 tickets on a 38-article made-up KB | Thresholds are indicative only | Accepted for the demo |
| K5 | **An unusable groundedness reply, including a provider outage on that call, becomes `fabrication`** rather than `ai_unavailable` | The reason is less precise in that case; the route (`handoff`) is the same | Accepted |
| K6 | No authentication on any endpoint, and no rate limit | Anyone who can reach the API can submit and read tickets | Out of scope for the demo |
| K8 | **Migration `f700abe46dbd` was edited** to create its enum type first (it failed on any fresh database). This breaks the rule never to edit a revision. The following revision `a1b2c3d4e5f6` drops the old tables and rebuilds `ticket`, so existing demo rows are lost and the downgrade is not supported | Fresh databases migrate; old data is not kept | Accepted |
| K9 | Chroma index is a local directory (`CHROMA_DIR`), shared by API and worker through a Docker volume | Not suited to several hosts | Accepted |
| K10 | The guardrails are regex patterns and miss paraphrased attacks | Some injections reach the model; the prompts and the groundedness check are the second line | Accepted |
| K12 | **Model fallback is built (`LLM_FALLBACK_MODELS`) but not tested against a live outage.** Only the request body is unit tested. Embeddings have no fallback, and rerank falls back to cosine order | If a fallback model rejects structured output, the call fails and the ticket goes to `handoff` (`ai_unavailable`) | Open. Check once by setting a bad `LLM_MODEL` with the fallbacks on |
| K13 | **The Chroma index was built before the rename to Tidepay**, so the 38 chunks and the image copy of the index may still say "Halcyon Pay". Run `make ingest` (38 embedding calls), then rebuild the image | Sources and drafts can show the old name until then | Open, needs a go-ahead because it calls the embedding model |
