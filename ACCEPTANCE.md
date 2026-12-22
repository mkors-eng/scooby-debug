# Acceptance contract (freeze before development)
- Monetary values are integer cents; operations accept positive amounts only.
- Transfers conserve the total across accounts; deposits and withdrawals change it by the specified amount only.
- Invalid account, insufficient funds or invalid amount: reject and leave all balances and history unchanged.
- Successful operations have exactly one matching history record. A repeated operation identifier must not change balances twice.
- Run the baseline suite and current failed case on identical fixtures before and after a patch. Preserve past regressions. Report actual counts and exit codes; failed/timeout/unknown is not pass.
- Candidate must pass independent checks and have a recorded commit/diff before promotion. Never claim universal correctness from finite tests.
- UI displays run id, scenario id, agent activity, before/after results, actual diff, commit and deployment evidence. UI status derives from controller events, not timers.
- Stop prevents new cases and terminates active jobs within a bounded timeout; no promotion after stop. Last verified release survives failures.
- Demo success: one real initially failing case repaired autonomously, independent rerun passes, real merge/deploy recorded. Aim for multiple cases only after this works.
