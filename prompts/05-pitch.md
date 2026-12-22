# 5. Pitch: 3 minutes
Judged on: most exciting demo, most exciting factory line, most productive factory. Lead with the climbing suite count: 73 of 137 to [N] of 137, [N] repairs merged in [M] minutes, 0 merged without proof.

Fill every [bracket] with a number from a real run. Delete any line you cannot support.

**0:00 to 0:25, hook.** "AI agents can write code. But when an agent says 'fixed', who checks? Meet Scooby-Debug: a software factory where no agent's word counts as proof."

**0:25 to 0:55, the case.** Show the failing test. "This is a small fictional bank, version 0.1. We openly list what it does not do yet. A seeded selector, not an agent, picked this case: [case]. The test fails: [plain description, for example: the same payment sent twice is charged twice]."

**0:55 to 1:40, the repair.** Show the timeline and the diff. "Velma finds the cause. Daphne writes the patch, and she can only write inside a disposable copy. If she tries to touch the tests, a hook blocks her. This is the real diff: [N] lines in one file."

**1:40 to 2:25, the proof.** Show before and after. "Before: [X] passed, [Y] failed. After: [X] of [X] passed. Then a script, not an agent, checks the hashes of the code and the evidence. Change either one and the verdict becomes UNKNOWN. In testing we told Scooby the repair had passed when it had not. He read the evidence and answered FAIL."

**2:25 to 2:45, shipped.** "Only then is it merged: commit [hash], running at [target]. Human interventions: [N]."

**2:45 to 3:00, limits.** "Tests cover [N] scenarios, not every possible bug. Next we would move verification to a separate machine. Thank you."

A full repair takes minutes, so start one before you go on stage and present a recorded run. Say which one is live and which is recorded.

## Likely questions
- **Did you plant the bugs?** "No hidden bugs. Version 0.1 covers the happy path, and its docstring lists the four missing safeguards. The agents were not given the fixes."
- **Did you pick an easy seed?** "We chose seed 46 because its three cases need three different repairs. The seed fixes the order; anyone can rerun it."
- **Are 64 failing tests 64 bugs?** "No. They are four missing behaviours, 16 scenarios each."
- **Can an agent cheat?** "Not by editing tests or evidence: the hook blocks writes, the runner refuses changed tests and the verdict checks hashes. Remaining gap: candidate code runs in the same process as the tests, so we also review the diff."
- **Why several agents?** "Separate permissions. The one who writes code cannot run or judge the tests."
- **What was prepared before the event?** Answer exactly: the bank, tests, runner, agent roles, controller, a first dashboard and several test runs were built earlier the same day. Built and run here: [list].
- **Would it work on a real codebase?** "The loop would, if that codebase has tests you trust. That is the real requirement."
