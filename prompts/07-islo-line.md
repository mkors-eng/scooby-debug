# 7. Islo Line: paste into the Islo chat with the Factory "Mystery Inc." selected
Create a Machine and a Line in this Factory. Show me the plan first, then build it.

Machine "scooby": repository mkors-eng/scooby-debug, branch prep/bank-baseline, level Build, size Small, Python 3.11 or later with pytest.

Create the branch release/islo from prep/bank-baseline. The Line works only against release/islo. Never push to main, prep/bank-baseline or release/demo.

Line "mystery-repair", started by hand with one input, `case` (a case ID such as invalid_amount-03). One run at a time. Stages:

1. **phantom** (Prompt, read-only). "Describe the selected case from scenarios/catalog.json in two plain sentences. Do not choose or change the case."
2. **shaggy-before** (Script). From a fresh branch `islo/<case>-<run id>` created from origin/release/islo:
   `git show origin/release/islo:factory/islo_gate.py | python3 - --base origin/release/islo --case <case> --before`
   If the exit code is not 0, end the run as "nothing to repair".
3. **velma** (Prompt, read-only). "Find the root cause of the failing case from src/, tests/CONTRACT.md and the test output. Do not edit anything. Report the cause and the smallest behaviour that is missing."
4. **daphne** (Prompt). "Make the smallest patch in src/ that fixes the cause Velma reported. Change nothing outside src/. Do not weaken or edit tests. Do not look at other branches or pull requests: some contain finished repairs. Commit the change."
5. **shaggy-after** (Script), the gate. The same command as in stage 2 without `--before`. Exit code 0 is the only pass. No agent may override it. On exit code 1, return to velma once with the output. After a second failure, or on exit code 2, stop the run without a pull request.
6. **scooby** (Prompt, read-only). "Review the diff and the gate output. Report anything the tests cannot show, such as code that detects the tests. Start with OBJECTION or NO OBJECTION." An OBJECTION stops the run without a merge. NO OBJECTION never replaces a gate pass.
7. **ship** (Script). Run the gate command once more; continue only on exit code 0. Push the branch, open a pull request to release/islo titled "Islo repair <case>" with the complete gate output and Scooby's review in the body, then merge it with a merge commit.

The Line itself plays Fred: it keeps the order. If seven stages are not possible, merge phantom into velma, but keep both gate scripts and scooby.

Requirements: the gate must run the copy of islo_gate.py from release/islo, never from the repair branch. Stopping a run must prevent the merge. Then start one run with case = repeat_operation-09 and show me its result.
