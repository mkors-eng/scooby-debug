# 1. Build the controller (paste at 16:50)
Read CLAUDE.md, ACCEPTANCE.md, docs/ARCHITECTURE.md and tests/CONTRACT.md. The bank, the test suite, the runner, the verdict script and the six agents already exist and work. Do not change `src/`, `tests/`, `scenarios/`, `scripts/` or `.claude/`. Build only the controller, in `factory/controller.py`, using the Python standard library.

One run, strictly in this order, one case at a time:
1. Select cases with `select()` from `scripts/select_scenario.py` (`--seed`, `--count` 1 to 3).
2. Create `worktrees/<candidate>` on branch `candidate/<candidate>` from the current commit.
3. Start `claude --agent fred -p --no-session-persistence --output-format stream-json --verbose "Start a repair run. case: <id>. candidate: <name>."` in its own process group, with stdin closed and a 10 minute limit. This exact command worked in rehearsal.
4. Take the before and after run IDs from the `runs/*/result.json` files for this candidate and case. Never take results from agent text.
5. Call `evaluate()` from `scripts/evidence.py`. This is the gate. Only PASS continues.
6. If the before run passed, record "nothing to repair" and go to the next case.
7. On PASS: commit the candidate, merge it into the release branch, add the case ID to `tests/regression_cases.json` and commit that as the controller. Run the full suite before and after the merge; if any case that passed before now fails, undo the merge with a revert commit.
8. On FAIL, UNKNOWN, timeout or STOP: do not merge. Keep the worktree and the evidence.

Events: append one JSON object per line to `runs/events.jsonl` with timestamp, run_id, case_id, agent, stage, status, summary, artifact_ref. Status is one of pending, running, pass, fail, stopped, blocked. Derive agent activity from the stream: `Agent` tool calls name the agent in `subagent_type`. Match the format in `docs/sample_runs/events.jsonl` exactly, including stage names (add `stop` and `deploy`); the dashboard is built against it. `run_id` is the controller run; `artifact_ref` is a path below `runs/` or a commit. Write an event only when something happened. Another developer owns `factory/dashboard.py`; do not touch it.

STOP: a `runs/STOP` file ends scheduling and terminates the active process group within 10 seconds. `scripts/run_tests.py` starts pytest in a separate session, so confirm that no pytest process survives. Never merge after STOP.

Work in this order and show me real output after each step: (a) one case end to end with merge, (b) STOP during a run, (c) three cases in a row. Do not build the UI. Do not deploy. Do not use a permission bypass.
