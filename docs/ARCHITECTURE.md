# Architecture
Keep the controller deterministic. Fred coordinates; a Python controller owns state, limits, cancellation, test execution and promotion. Agents are workers, not authorities over the gate.

START -> select seeded scenario -> run against candidate fixture -> if pass record and continue -> if fail capture evidence -> diagnose -> patch in candidate worktree -> run independent gate -> fail: retry within budget / pass: commit and promote -> next case -> STOP or limit.

Use separate trusted verification environment and read-only expectations. Run untrusted candidate with no secrets, no outbound network, bounded resources and time. Tests invoke only in-process local bank functions. Do not let the scenario selector run shell commands. Validate all paths and case IDs. Agent prompts are not enforcement. Store append-only evidence outside the candidate worktree. Keep the dashboard read-only except authenticated local START/STOP.

Event JSONL schema: timestamp, run_id, case_id, agent, stage, status, summary, artifact_ref. Status enum: pending/running/pass/fail/stopped/blocked. Record actual stdout/exit codes separately, with secrets redacted. Use controller state to render, never simulated progress.

MVP: one worker at a time, one bank module, trusted pytest suite, bounded scenario generator, a subprocess adapter to installed Claude Code or organizer-provided agent runtime, Git diff and Streamlit UI. Verify runtime flags locally with `claude --help`. No invented API endpoints. Confirm Islo deployment mechanism onsite. Prefer one real end-to-end case over six parallel agents or visual polish.
