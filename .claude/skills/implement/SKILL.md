---
name: implement
description: Implement an approved task from docs/plans or a set of acceptance criteria in the ticket router, test first, with the architecture tests.
---

# Implement a plan task

1. Read `AGENTS.md`, the task in `docs/plans/`, and every rule and AC it touches in `docs/specs/`.
2. Write the failing test first, AC id in the name. Fakes only (`tests/fakes.py`): a test that calls a real model or the network is a bug.
3. Implement within the task's files. Put SQL in a repository, routing in `workflow/routing.py`, prompts in `ai/prompts/`.
4. Run `pytest -q` (includes `tests/architecture/`).
5. Report any deviation from the task under the heading `Process deviations this run`, before reporting success. Write `Process deviations this run: none.` if there were none.
