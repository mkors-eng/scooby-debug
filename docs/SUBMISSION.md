# Submission
**Team:** Mystery Inc. · **Members:** Mark Korshever (GitHub mkors-eng), Product; Evgenia Gimelshtein, Product
**Project:** Scooby-Debug
**Tagline:** A detective squad on Islo that finds the cause of a bug, repairs it and delivers a tested fix.
**Repository:** https://github.com/mkors-eng/scooby-debug
**Promoted Line:** mystery-repair · **Theme:** midnight, accent #bce85d

## Pitches
- **Demo:** A bank pays out 37 cents it does not have. Follow the Scooby squad through a real Islo run: the clue, the culprit, a four-line fix, 137 of 137 checks green, case closed. Then five tricksters try to fool the squad, and all five are caught.
- **Line:** mystery-repair takes one bug from clue to merged fix in seven steps: Phantom presents it, Shaggy reproduces it, Velma finds the cause, Daphne repairs it, Shaggy retests everything, Scooby reviews the evidence, Ship merges. It started on schedule and merged a fix with zero clicks. If anything is unclear, nothing ships.
- **Factory:** 8 verified repairs merged as 8 pull requests: 4 by the local factory in 7 min 19 s and 4 by the Islo Line. No passing test was lost. Islo: 4 of 5 runs succeeded, about $0.48 per merged pull request, failed runs included.

## Description
Software faces more cyber risk every day, and weak spots do not wait. When an AI agent says "fixed", who checks?

Scooby-Debug is a repair factory run by one squad of agents. Fred (team lead) plans and delegates. Phantom (case presenter) describes the fault. Shaggy (tester) reproduces it and runs the checks. Velma (investigator) finds the root cause. Daphne (developer) fixes the code. Scooby (evidence reviewer) may object, but cannot approve.

Every fix has to earn its merge. The failure must be reproduced first. The repair must pass that case without losing any test that passed before, and it may change only application code. Missing, changed or unclear evidence means no merge.

The squad works on a small fictional bank whose version 0.1 openly lacks four safeguards: checks on amounts, accounts and available funds, and detection of repeated operations.

During the hackathon the local factory merged 4 repairs in two runs, 7 min 19 s from start to finish (pull requests 1 to 4), and the full suite went from 73 to 137 of 137 passing tests. No human stepped in while it ran. As an Islo Line, the same squad repaired four of the same safeguards again on a separate branch (pull requests 5 to 8), from 73 to 137 of 137. The last run was started by a schedule, not by a person.

## How it works
1. **Phantom (case presenter)**, agent: describes the case. The case is chosen outside the agents.
2. **Shaggy (tester)**, script on Islo: reproduces the failure on the release branch.
3. **Velma (investigator)**, agent: finds the root cause and edits nothing.
4. **Daphne (developer)**, agent: patches `src/` only.
5. **Shaggy (tester)**, the gate script, read from the release branch: compares both versions with the trusted tests. PASS, FAIL or UNKNOWN. A failure returns to Velma once.
6. **Scooby (evidence reviewer)**, agent: may object, cannot approve what the script rejected.
7. **Ship**, script: runs the gate again, opens the pull request with the evidence and merges it, only after PASS.

**Fred (team lead)** leads the squad in the local factory. On Islo, the Line itself does his part and keeps the order.

It runs in two places: as the Islo Line `mystery-repair`, started by hand or by a schedule, and as a local controller with a live dashboard and a STOP button that ended a live run in under one second.

## Challenges
The first Islo run failed while installing Python tools, before any repair; we fixed the setup. In a later run the platform cut off the review stage before it saved its answer. The Line did not guess: it waited, and merged only after we asked for a second review and that review passed.

The tests run in the same process as the candidate code, so tests alone cannot stop deliberately malicious code. The 137 tests do not cover every bug: a deposit or withdrawal for an unknown account still raises the wrong error type.

The four missing safeguards were known and documented in advance, and we chose a seed whose cases need different repairs. The Islo runs repair the same four safeguards again, on a separate branch. The bank, tests, agent roles, controller and first dashboard were built earlier the same day. The Islo Line, all the merged repairs, the new dashboard look and the video were made during the hackathon.

## What's next
Start the Line whenever a pull request opens. Run candidate code in a separate container, so it cannot touch the test process. Point the squad at a real open-source project with a trusted test suite.

## Pull requests
- https://github.com/mkors-eng/scooby-debug/pull/1 Repair invalid_amount-03
- https://github.com/mkors-eng/scooby-debug/pull/2 Repair unknown_account-14
- https://github.com/mkors-eng/scooby-debug/pull/3 Repair insufficient_funds-04
- https://github.com/mkors-eng/scooby-debug/pull/4 Repair repeat_operation-09
- https://github.com/mkors-eng/scooby-debug/pull/5 Islo repair repeat_operation-09
- https://github.com/mkors-eng/scooby-debug/pull/6 Islo repair invalid_amount-03
- https://github.com/mkors-eng/scooby-debug/pull/7 Islo repair unknown_account-14
- https://github.com/mkors-eng/scooby-debug/pull/8 Islo repair insufficient_funds-04
