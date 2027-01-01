---
name: verify
description: Close out a unit of work on the ticket router with an acceptance-to-test map, the full suite, and a security and secrets pass.
---

# Verify

1. Map every AC in the touched specs to a test (`grep -rn "test_ac_" tests`). List any AC without a test.
2. `pytest -q` passes with no network and no keys.
3. `grep -rniE "zendesk|slack|auto_resolve|human_review|escalate" src` finds nothing.
4. Security pass: no ticket text or email in logs; no secrets in the diff (`git diff | grep -i "api_key\|secret"`); prompts keep ticket text and sources inside tags as data; every model reply is parsed or fails safe; inputs are bounded (length limits in `TicketCreate`).
5. With keys available: `make ingest && make calibrate && make demo`. Every group lands on its expected route, or the difference is written in `docs/KNOWN_ISSUES.md`.
6. State what was run and what was not.
