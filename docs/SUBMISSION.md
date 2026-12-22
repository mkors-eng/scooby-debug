# Submission draft
Fill every [bracket] from recorded results; delete what cannot be supported. Deadline 18:30.

**Team:** [name] · **Members:** [name, GitHub, role]
**Project:** Scooby-Debug
**Tagline:** The software factory that never takes an agent's word for it.
**Repository:** https://github.com/mkors-eng/scooby-debug
**Promoted Line:** mystery-repair · **Theme:** midnight, accent #c4f064

## Pitches
- **Demo:** Mystery Inc. takes a broken bank and repairs it live, case by case, from 73 to 137 of 137 tests, with no human in the loop. Then five scripted cheats try to fool it, and none gets through. [timestamp]
- **Line:** The agent that writes the patch cannot judge it. A script from the trusted branch reproduces the failure, tests the repair and alone decides whether it ships. An unclear result counts as no.
- **Factory:** 4 verified repairs merged as pull requests in 7 min 19 s; the full suite went from 73 to 137 of 137, with no passing test lost.

## Description
AI agents can write code. But when an agent says "fixed", who checks?

Scooby-Debug is a repair factory in which no agent's word counts as proof. It works on a small fictional bank whose version 0.1 openly lacks four safeguards: checks on amounts, accounts and available funds, and detection of repeated operations. A seeded script, not an agent, picks a failing scenario. Velma finds the cause and Daphne writes the smallest patch.

Then a script decides. The failure must be reproduced first. The repair must pass that case without losing any test that passed before, and it may change only application code. Missing, changed or unclear evidence means no merge. Every verified repair becomes a pull request that carries its evidence.

During the hackathon the factory merged 4 repairs in 7 min 19 s (pull requests 1 to 4) and the full suite went from 73 to 137 of 137 passing tests.

## How it works
1. **Phantom** (agent) describes the case. A script chose it.
2. **Shaggy** (script) reproduces the failure on the release branch.
3. **Velma** (agent) finds the cause and edits nothing.
4. **Daphne** (agent) patches `src/` only.
5. **Shaggy** (script from the release branch) compares both versions with the trusted tests: PASS, FAIL or UNKNOWN.
6. **Scooby** (agent) may object, but cannot approve what the script rejected.
7. **Ship** (script) opens and merges the pull request, only after PASS.

It runs in two places: as an Islo Line [confirm after the first run] and as a local controller with a live dashboard and a STOP button that ended a live run in under one second.

## Challenges
The tests run in the same process as the candidate code, so tests alone cannot stop deliberately malicious code. The tests cover 137 checks, not every possible bug.

## Prepared earlier the same day
The bank, tests, agent roles, controller and first dashboard, plus test runs. Done during the hackathon: [list from git history after 16:50].

## Video, at most 3 minutes
1. The mystery: the fictional bank breaks its own rules. Mystery Inc. takes the case.
2. The real run on the dashboard, sped up and labelled as sped up: the crew at work, 73 to 137.
3. One real repair: diff, verdict, merged pull request.
4. "And if an agent lies?" Short clip of `python3 factory/cheat_demo.py`, labelled as scripted.
5. The Islo Line and a finished run.
6. "Agents write. Evidence decides."
