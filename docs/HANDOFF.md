# Handoff for a new Claude Code session
Read this first, then CLAUDE.md. Talk to the user in Russian, briefly. Everything in the repository stays in English.

**Done:** bank v0.1, 137 tests (64 fail by design of an openly limited baseline, see reports/baseline_v0.1.md), runner, evidence verdict, guard hook, six agents. Two full repairs run by Fred passed on the first attempt (152 s and 98 s).
**Also done:** `factory/controller.py`: worktree, Fred, evidence gate, merge, full suite before and after, revert, events, STOP. `factory/check_controller.py` tests it without agents (57 checks, about 10 s).
The dashboard (`factory/dashboard.py`) is merged.
**Not done:** deployment; three full cases in one run.

## Controller: real results on 2026-12-22
| Run | Result |
|---|---|
| Seed 1, `invalid_amount-11` | PASS, merged in 95 s, full suite 73 to 89 of 137, none lost |
| Seed 4, `--count 3` | `unknown_account-03` PASS and merged in 97 s; `unknown_account-07` nothing to repair; STOP during `repeat_operation-04`, all processes gone and nothing merged after it, 0.8 s |
| Seed 8, START and STOP from the dashboard | Stopped in 0.6 s, nothing merged |
| Event run, 16:50 to 16:57: seed 46 with `--count 3`, then seed 5, both with `--publish` | 4 of 4 PASS, pull requests 1 to 4 merged into `release/demo`, full suite 73 to 137 of 137, 7 min 19 s |

These runs and their records are on local branches `test/controller-1` and `test/controller-2`, which contain repairs: same rule as `rehearsal/*`.

`release/demo` now holds the repaired bank. Known gap the 137 tests do not cover: a deposit or withdrawal for an unknown account raises `KeyError`, but the contract asks for `ValueError`.

## Using it at the event
    git checkout -b release/demo prep/bank-baseline
    python3 factory/controller.py --seed 1

Stop with `touch runs/STOP` from another terminal, or Ctrl-C.

- It merges into the checked-out branch and refuses `main`. Do not edit tracked files or switch branches during a run: it then refuses to merge.
- `--publish` turns every merged repair into a merged GitHub pull request with its evidence. Push the branch first: `git push -u origin release/demo`. Used for pull requests 1 to 4.
- A handled STOP file moves into the run's folder. One left from before blocks a start; remove it with `rm runs/STOP`.
- Keep `worktrees/` until the demo is over: the verdict of a finished run needs it.
- Exit codes: 0 done, 1 failed, 2 unknown, 3 refused, 4 stopped.
- Start the dashboard with `.venv/bin/streamlit run factory/dashboard.py --server.address 127.0.0.1`. It fits 1440 x 900. Known defect: a full timeline cuts off its newest line, such as the STOP event; show 8 events instead of 10.

## Rules

- Work branch: `prep/bank-baseline`. `main` does not have the bank yet; merge only when the user says so.
- Finished repairs are archived on local branches `rehearsal/*` and `test/controller-*`. Do not check them out or copy from them: the agents must solve the cases themselves.
- Do not repair the bank by hand. The four missing behaviours are the demo material.
- Islo: account ready, the GitHub app can access only this repository. On its Linux machine the runner refuses to run (no `sandbox-exec`) and Claude Code did not answer. Run the loop on the Mac. Islo can share a port through a public link.
- Commit as the configured Git user; ask before changing it.
- Codex builds only the dashboard, in a separate folder. See prompts/06-codex-dashboard.md.
- Plan and times: docs/HACKATHON.md. prompts/01-build.md is finished except three full cases in a row.
