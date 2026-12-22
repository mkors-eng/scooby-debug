# Submission
Submitted Dec 22 2026, 18:25 Israel time: https://htfbw55r6rnhk64bq6z9g7r5z.ca-1.share.islo.dev/s/mystery-inc

**Team:** Mystery Inc. · **Members:** Mark Korshever (GitHub mkors-eng), Product; Evgenia Gimelshtein, Product
**Project:** Scooby-Debug
**Tagline:** A detective squad on Islo. It takes the case, finds the culprit in your code and delivers a tested fix.
**Repository:** https://github.com/mkors-eng/scooby-debug
**Promoted Line:** mystery-repair

## Pitches
- **Demo:** The Case of the Missing 37 Cents. A bank pays out money it does not have, and the Scooby squad takes the case in a real Islo run: clue, culprit, four-line fix, case closed. Five tricksters get caught. The fee? 48 cents of Scooby Snacks.
- **Line:** Seven steps, zero clicks. mystery-repair woke up on schedule, reproduced the bug, found the cause, wrote a four-line fix, retested all 137 checks, reviewed the evidence and merged pull request 8. A failed check sends the case back to Velma once. If anything is unclear, nothing ships.
- **Factory:** 8 verified fixes, 8 merged pull requests in one evening. On Islo: 4 of 4 weak spots closed, 137 of 137 checks green (up from 73), $0.48 per merged fix with every run included. The local factory closed the same four in 7 min 19 s. Not one working check was lost.

## Description
**17:48. A new case lands.** A customer has $713.93 and sends $714.30. The bank says yes. The balance is now minus 37 cents, and nobody noticed.

Scooby-Debug is a detective squad for software bugs, built as a working Line on Islo. You give it a case. It gives you a tested fix, merged, with all the evidence attached.

**The squad**
- **Fred (team lead)** plans and delegates
- **Phantom (case presenter)** describes the fault
- **Shaggy (tester)** makes it happen again, then retests everything
- **Velma (investigator)** finds the root cause
- **Daphne (developer)** fixes the code
- **Scooby (evidence reviewer)** may object, cannot approve

**How the case ended.** Velma followed the money: nobody checked the balance. Daphne wrote four lines. All 137 checks turned green, Scooby had no objection, and the fix was merged as pull request 8. A schedule started this run, and nobody touched it until the merge.

**The score on Islo:** 4 of 4 weak spots closed, checks passed up from 73 to 137 of 137, $0.48 per merged fix. That is the squad's fee in Scooby Snacks. The bank keeps its money, the squad gets its treats, everybody wins.

**Where you could use it.** Picture an online shop that charges a customer twice at night. The Line wakes up, reproduces the bug, repairs it and tests everything. In the morning you open a ready fix with the evidence. This is an example, but our Line already repaired this kind of bug in the demo bank: a repeated operation, pull request 5.

The bank and its money are fictional, and its four weak spots were known in advance.

## How it works
1. **The clue.** Phantom (case presenter) reads the case and describes the fault in two sentences.
2. **It happens again.** Shaggy (tester) reproduces the failure. If nothing is broken, the case ends here.
3. **The culprit.** Velma (investigator) finds the root cause. She edits nothing.
4. **The fix.** Daphne (developer) writes the smallest repair, in the application code only.
5. **Try it all again.** Shaggy (tester) runs every check on the old and the new version. The bug must be gone and nothing that worked may break. If it fails, the case returns to Velma once.
6. **The evidence.** Scooby (evidence reviewer) looks for tricks the checks cannot see. He may object, but he cannot approve a failed fix.
7. **Case closed.** Ship checks everything once more, opens a pull request with the evidence and merges it.

On Islo the Line itself does the job of **Fred (team lead)**: it keeps the order. You can start the Line by hand or on a schedule. The same squad also runs locally, led by Fred, with a live dashboard and a STOP button.

**Can the squad be fooled?** We scripted five tricks, such as swapping the tests or only claiming "fixed". All five were caught.

## Challenges
**A false start.** Our first Islo run stopped while installing Python tools, before any repair. We fixed the setup, and the next four runs all ended with a merged fix.

**A lost answer.** In one run the platform cut off Scooby's review before it was saved. The Line did not guess. It waited, we asked for a second review, and only then did it merge.

**What we are honest about.** The four weak spots are the same ones on Islo and in the local factory, repaired on two separate branches. We picked cases that need different repairs. The 137 checks do not catch everything: a deposit or withdrawal for an unknown account still gives the wrong error type. The checks run in the same process as the repaired code, so they are no defense against deliberately malicious code. The bank, its tests, the agent roles, the local controller and a first dashboard were built earlier the same day. The Islo Line, all eight repairs, the new dashboard design and the video were made during the hackathon.

## What's next
- Wake the squad whenever a pull request opens, not only by hand or on a schedule.
- Run each repaired version in its own sealed container.
- Take the first case outside our demo bank: a real open-source project with a good test suite.

## Featured Line
One bug in, one tested and merged fix out. Seven steps: the clue, the reproduction, the culprit, the fix, the full retest, the evidence review and the merge. It works like a real investigation: every step needs the evidence of the step before. It ran on schedule from clue to merge with zero clicks, for about 48 cents per merged fix.

## Pull requests
- https://github.com/mkors-eng/scooby-debug/pull/1 Local factory: invalid amounts closed
- https://github.com/mkors-eng/scooby-debug/pull/2 Local factory: unknown accounts closed
- https://github.com/mkors-eng/scooby-debug/pull/3 Local factory: missing funds closed
- https://github.com/mkors-eng/scooby-debug/pull/4 Local factory: repeated operations closed
- https://github.com/mkors-eng/scooby-debug/pull/5 Islo Line: repeated operations closed
- https://github.com/mkors-eng/scooby-debug/pull/6 Islo Line: invalid amounts closed
- https://github.com/mkors-eng/scooby-debug/pull/7 Islo Line: unknown accounts closed
- https://github.com/mkors-eng/scooby-debug/pull/8 Islo Line: missing funds closed
