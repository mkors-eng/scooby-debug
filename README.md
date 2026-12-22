# Scooby-Debug
An autonomous repair loop in which no agent's word counts as proof. Built for the Autonomous Engineering Hack Night. All bank data is fictional.

A seeded script picks a scenario. Agents reproduce the failure, diagnose it and patch a disposable copy. A separate script decides PASS, FAIL or UNKNOWN from recorded evidence.

## Why trust the result
- The agent that writes code cannot edit tests or run them. A hook blocks it.
- The test runner refuses to run if the tests, scripts or rules differ from the commit.
- Candidate code runs without network access and cannot write outside a temporary folder.
- The verdict checks hashes of the code and the evidence. A later change gives UNKNOWN.
- A repair must reproduce the failure first, then pass that case and every case that passed before.

Limits: tests cover 128 scenarios, not every bug, and separation is by policy within one macOS account. See docs/ARCHITECTURE.md.

## Status
| Part | State |
|---|---|
| Bank v0.1, 137 tests, runner, verdict, six agents | Working; baseline in reports/baseline_v0.1.md |
| Controller, automatic merge, STOP | Working; two real repairs merged on test branches, live STOP in under 1 s |
| Three full cases in one run | Not shown yet: the real `--count 3` run was stopped on purpose during case 3 |
| Dashboard | Working locally; START and STOP tested with real agents |
| Deployment | Not built yet |

## Try it
    PYTHONPATH=src python3 -B -m pytest tests -p no:cacheprovider
    python3 scripts/check_controls.py
    python3 factory/check_controller.py

The first command shows 64 failures on the v0.1 baseline: four safeguards it openly does not implement, 16 scenarios each. The last command tests the controller with a scripted stand-in for the agents.

Start a run on a release branch (never `main`), and stop it from another terminal:

    python3 factory/controller.py --seed 1
    touch runs/STOP

To run a repair by hand, see prompts/02-run.md.
