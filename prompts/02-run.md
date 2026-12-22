# 2. Run it by hand (fallback if the controller is not ready)
Commit everything first; the runner refuses uncommitted verifier files.

    python3 scripts/select_scenario.py --seed N
    git worktree add worktrees/NAME -b candidate/NAME
    claude --agent fred

Then tell Fred: `Start a repair run. case: CASE_ID. candidate: NAME.`

When Fred finishes, check the evidence yourself:

    python3 scripts/verdict.py --before BEFORE_RUN_ID --after AFTER_RUN_ID

Commit and merge the candidate only if this prints `VERDICT: PASS`. If it prints FAIL or UNKNOWN, say so in the demo.

Seeds whose first case fails on the v0.1 baseline: 1, 4, 5, 8, 10, 11. Seeds 2, 3, 6, 7, 9 and 12 select cases that already pass.
