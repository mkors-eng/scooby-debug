# Scooby-Debug
An autonomous repair loop in which no agent's word counts as proof. Built for the Autonomous Engineering Hack Night. All bank data is fictional.

Software faces more cyber risk every day. The Scooby squad repairs a weak spot in the code and shows the evidence. A script picks the case. Automatic tests, not AI, decide: PASS, FAIL or UNKNOWN.

## The Scooby squad
| Agent (role) | Job |
|---|---|
| **Fred** (team lead) | plans and delegates |
| **Phantom** (case presenter) | describes the fault |
| **Shaggy** (tester) | reproduces it and runs the checks |
| **Velma** (investigator) | finds the root cause |
| **Daphne** (developer) | fixes the code |
| **Scooby** (evidence reviewer) | may object, cannot approve |

The gate is a script and makes the decision. On Islo, the Line itself does Fred's part and both Shaggy stages are scripts.

## Why trust the result
- The agent that writes code cannot edit tests or run them. A hook blocks it.
- The test runner refuses to run if the tests, scripts or rules differ from the commit.
- Candidate code runs without network access and cannot write outside a temporary folder.
- The verdict checks hashes of the code and the evidence. A later change gives UNKNOWN.
- A repair must reproduce the failure first, then pass that case and every case that passed before.

Limits: tests cover 128 scenarios, not every bug, and separation is by policy within one macOS account. See docs/ARCHITECTURE.md.

## Results, Dec 22 2026
Local run, 16:50:00 to 16:57:19, no human action while it ran:

| Pull request | Repaired case | Full suite passed |
|---|---|---|
| #1 | invalid_amount-03 | 73 to 89 of 137 |
| #2 | unknown_account-14 | 89 to 105 |
| #3 | insufficient_funds-04 | 105 to 121 |
| #4 | repeat_operation-09 | 121 to 137 |

The Islo Line `mystery-repair` repaired four of the same safeguards again, from the v0.1 baseline into `release/islo`: pull requests #5 to #8, full suite 73 to 137 of 137. 4 of 5 Islo runs succeeded: the first failed while installing Python tools, before any repair. In the unknown_account-14 run the review stage was cut off by the platform, and we asked for one retry. The last run was started by a schedule, not by a person. Otherwise the Line is started by hand.

The bank is fictional and its four missing safeguards were known and documented in advance. Known gap: a deposit or withdrawal for an unknown account raises `KeyError` instead of `ValueError`; the 137 tests do not cover it. A live STOP ended a run in under 1 second. Nothing is deployed to a server.

## Try it
    PYTHONPATH=src python3 -B -m pytest tests -p no:cacheprovider
    python3 scripts/check_controls.py
    python3 factory/check_controller.py

On the v0.1 baseline (branch `prep/bank-baseline`) the first command shows 64 failures: four safeguards it openly does not implement, 16 scenarios each. On `release/demo` all 137 pass. The last command tests the controller with a scripted stand-in for the agents.

Start a run on a release branch (never `main`), and stop it from another terminal:

    python3 factory/controller.py --seed 1
    touch runs/STOP

To run a repair by hand, see prompts/02-run.md.
