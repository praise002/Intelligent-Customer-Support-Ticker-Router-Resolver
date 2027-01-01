---
name: spec-change
description: Change the behaviour of the ticket router by editing the spec first, then tests named by acceptance id, then code.
---

# Change behaviour

1. Read `AGENTS.md`, the relevant file in `docs/specs/` and `docs/KNOWN_ISSUES.md`.
2. Edit the spec: add or amend a rule (`R-...`) and its acceptance criteria (`AC-...`). Give new items new ids. Strike removed ones, do not renumber. Update the spec's Status line.
3. Write the failing test, with the AC id in its name (`test_ac_wf_07_...`). Run it and confirm it fails for the expected reason, not an import error.
4. Change the code until it passes. Keep the layering in `AGENTS.md`.
5. Run `pytest -q`. Update `docs/KNOWN_ISSUES.md` if a limit or bug changed.
