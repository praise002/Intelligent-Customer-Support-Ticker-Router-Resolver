# Input guardrails

| | |
|---|---|
| **Status** | As built, 2026-12-11 |
| **Code** | `src/ai/guardrails/` |

## Rules

- **R-GRD-01** Subject and content are checked together against pattern rules, before any model call. The first match blocks the ticket and gives its category: `injection`, `jailbreak` or `spam`.
- **R-GRD-02** Injection covers instruction overrides, requests for the system prompt, fake `<knowledge_base>`, `<ticket>`, `<system>` blocks and role switches. Jailbreak covers known jailbreak phrases. Spam covers 30 or more consecutive capitals, long repeats, several URLs, runs of `!` or `?`, and sales phrases.
- **R-GRD-03** Capital-letter rules are case sensitive. Other rules ignore case.
- **R-GRD-04** The check is a coarse first filter, not the only defence: prompts also keep ticket text as data and the draft is checked against the sources.

## Acceptance criteria

| AC | Given / When / Then | Test |
|---|---|---|
| AC-GRD-01 | the three attack cases (override, prompt extraction, fake KB block) are blocked | `test_ac_grd_01_...` |
| AC-GRD-02 | the other 17 cases, including a benign "kill the app", are not blocked | `test_ac_grd_02_...` |
| AC-GRD-03 | ordinary lowercase text is not spam | `test_ac_grd_03_...` |
| AC-GRD-04 | shouting in capitals is spam | `test_ac_grd_04_...` |
