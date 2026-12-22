# Bank contract used by the verifier
This file and the tests derive from ACCEPTANCE.md and scenarios/README.md, not from the bank code. Developer agents may read it but not change it.

## Interface
Module `phantom_bank`, class `Bank(initial_cents)`, where `initial_cents` maps account names to integer cents.

| Call | Effect |
|---|---|
| `deposit(operation_id, account, amount_cents)` | Credit `account` |
| `withdraw(operation_id, account, amount_cents)` | Debit `account` |
| `transfer(operation_id, source, destination, amount_cents)` | Debit `source`, credit `destination` |
| `balances()` | Mapping of every account to its balance |
| `history()` | List of records, oldest first |
| `reset()` | Restore opening balances, clear history |

A history record is a mapping with `operation_id`, `kind` (`deposit`, `withdrawal` or `transfer`), `source`, `destination` and `amount_cents`. `source` is `None` for a deposit; `destination` is `None` for a withdrawal.

## Rules
- Rejection: raise `ValueError` or a subclass, and leave all balances and history unchanged. Reject amounts that are not positive, unknown accounts, and debits above the available balance.
- Repeated operation ID: the second call must not change balances or history. It may return normally or raise `ValueError`.

## What each category runs
Every sequence starts from a new bank with the case's `initial_cents`.

| Category | Operations |
|---|---|
| `deposit` | Deposit into `destination` |
| `withdrawal` | Withdraw from `source` |
| `transfer` | Transfer `source` to `destination` |
| `insufficient_funds` | Withdrawal and transfer, each separately, for `amount_cents` and for one cent above the balance; all must be rejected |
| `invalid_amount` | Deposit, withdrawal and transfer, each separately; all must be rejected |
| `unknown_account` | Transfer to the unknown `destination`; must be rejected |
| `repeat_operation` | Deposit, withdrawal and transfer, each separately and sent twice with the same ID |
| `history_consistency` | Deposit, transfer, then withdrawal from `destination`, in one bank; replaying history must give the balances |

## Which tests run
- Without `SCOOBY_CASE_ID`: smoke tests and all 128 cases.
- With `SCOOBY_CASE_ID` (set by `scripts/run_tests.py`): smoke tests, the selected case and every case in `regression_cases.json`. Other cases are deselected, because one repair cannot be expected to fix unrelated known failures.

`regression_cases.json` lists the cases that already pass. After a repair is verified, the human or the controller adds the repaired cases, never a developer agent. Do not remove entries.

Run everything against the current source:

    PYTHONPATH=src python3 -B -m pytest tests -p no:cacheprovider

Do not add a pytest configuration file that puts `src` on the import path: the runner would then test this checkout instead of the candidate.
