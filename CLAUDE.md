# Factory operating rules
Read TASK.md, ACCEPTANCE.md and docs/ARCHITECTURE.md. Start repair runs with `claude --agent fred`, so the main session is Fred with Fred's tool limits, unless an external controller is implemented. Delegate focused work to project subagents. Do not equate agent agreement with proof.
- Work only on synthetic local bank data in a disposable candidate worktree. No real bank, public targets, network load or real credentials.
- The controller selects bounded predefined functional scenarios with `scripts/select_scenario.py --seed N`. Phantom only describes the selected case. No arbitrary network actions or exploit code.
- Developer changes application code only. The independent verifier and baseline expectations are outside developer write access; enforce this with actual OS/container permissions or a separate trusted CI checkout. Markdown instructions alone are not isolation.
- Record actual tool results and diffs. Never fabricate a test count, status, commit or deployment.
- On failure reproduce, diagnose, patch, retest. Max 2 repair attempts per case; max 3 cases per run, configurable within fixed bounds. Escalate if exhausted.
- Do not weaken tests, skip failures or modify expected outputs to pass. Preserve last verified release.
- STOP cancels scheduling and active worker process groups; never publish a cancelled candidate. Default to no remote deployment until destination and permissions are confirmed by human.
- Use integer cents; no real money. Keep implementation tiny. Do not use blanket permission bypass.
