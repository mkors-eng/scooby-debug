# Architecture
Keep the controller deterministic. Fred coordinates; a Python controller owns scenario selection, state, limits, cancellation, test execution and promotion. Agents are workers, not authorities over the gate.

START -> select seeded scenario -> run against candidate fixture -> if pass record and continue -> if fail capture evidence -> diagnose -> patch in candidate worktree -> run independent gate -> fail: retry within budget / pass: commit and promote -> next case -> STOP or limit.

Use separate trusted verification environment and read-only expectations. Run untrusted candidate with no secrets, no outbound network, bounded resources and time. Tests invoke only in-process local bank functions. Do not let the scenario selector run shell commands. Validate all paths and case IDs. Agent prompts are not enforcement. Store append-only evidence outside the candidate worktree. Keep the dashboard read-only except authenticated local START/STOP.

Event JSONL schema: timestamp, run_id, case_id, agent, stage, status, summary, artifact_ref. Status enum: pending/running/pass/fail/stopped/blocked. Record actual stdout/exit codes separately, with secrets redacted. Use controller state to render, never simulated progress.

MVP: one worker at a time, one bank module, trusted pytest suite, bounded scenario generator, a subprocess adapter to installed Claude Code or organizer-provided agent runtime, Git diff and Streamlit UI. Verify runtime flags locally with `claude --help`. No invented API endpoints. Confirm Islo deployment mechanism onsite. Prefer one real end-to-end case over six parallel agents or visual polish.

## Agent configuration and controls
Status: the pieces below are configured. The bank baseline (`src/phantom_bank.py`, v0.1) and the independent test suite (`tests/`, see `tests/CONTRACT.md`) exist. The controller (`factory/controller.py`) implements the loop, promotion gate and STOP. Deployment is not implemented.

| Concern | Mechanism | Enforced by |
|---|---|---|
| Orchestration | `claude --agent fred`; `tools: Agent(shaggy, velma, daphne, scooby, phantom)` | Claude Code and `.claude/hooks/guard.py` |
| Scenario selection | `python3 scripts/select_scenario.py --seed N [--count 1..3]` | Script; no agent selects |
| Test execution | Shaggy may run only `python3 scripts/run_tests.py --candidate NAME --case ID --phase before\|after` | Hook, then macOS `sandbox-exec` around candidate code |
| Developer writes | Daphne may write only `worktrees/<candidate>/src/**` | Hook |
| Verifier integrity | Runner refuses to run while verifier files differ from the current commit | Runner |
| Tests per run | Smoke tests, the selected case and every case in `tests/regression_cases.json`; the full 128 run separately | `tests/conftest.py` |
| Evidence verdict | `scripts/evidence.py` computes PASS, FAIL or UNKNOWN; the hook rejects a Scooby PASS or FAIL that differs from it | Hook; `scripts/verdict.py` for the controller |
| Promotion | Merge only after a PASS from `evaluate()`; the full suite runs before and after, and a merge that loses a passing test is reverted | `factory/controller.py` |
| STOP | `runs/STOP`, Ctrl-C or SIGTERM ends the run and every process it started, including pytest in its own session | `factory/controller.py` |
| Secrets | `Read` deny rules in `.claude/settings.json`; the six agents cannot read outside the project | Claude Code and hook |

The guard is a `PreToolUse` hook with `onFailure: "block"`, so tool calls are blocked if it cannot run. It applies to the six agents by name. It does not restrict a session started without `--agent fred`, which is treated as the human's own.

### Preparing a run
1. Commit the verifier files, including the test suite in `tests/`. Scenario tests must use the case ID as the pytest parameter ID; otherwise the runner reports `unknown`.
2. Select a case: `python3 scripts/select_scenario.py --seed N`.
3. Create the candidate: `git worktree add worktrees/case-001 -b candidate/case-001`.
4. Start `claude --agent fred` and give it the case ID and candidate name.

Evidence goes to `runs/<run_id>/`: `result.json`, `output.txt` and `candidate.diff`. This folder is ignored by Git and lies outside the candidate worktree. The runner allows two `after` runs per case and candidate.

### Checking the controls
Run `python3 scripts/check_controls.py` after changing the hook, runner, selector or evidence rules. It uses a dummy module in a temporary copy. It does not prove that Claude Code fires the hook, so also ask an agent to do something forbidden and confirm the block.

### Known limits
- The hook is a policy check inside one macOS user account, not OS-level separation of the developer and the verifier. A separate trusted CI checkout or container is still needed for that.
- Tests import candidate code into the pytest process, so malicious code could tamper with results in memory. The sandbox protects files and network, not the test process itself. Review the diff.
- `sandbox-exec` works on macOS only and Apple marks it deprecated. The runner refuses to run without it.
- `Read` deny rules cover Claude's file tools and recognised shell commands, not every subprocess in a human session.
- Scooby's verdict is advice. Promotion must use `scripts/verdict.py` or the same rules, never the agent's text.
