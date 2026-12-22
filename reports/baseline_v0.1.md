# Baseline results: Phantom Bank v0.1
Recorded 2026-12-22 on macOS with Python 3.14.5 and pytest 9.0.3. No repair has been made.

Command: `PYTHONPATH=src python3 -B -m pytest tests -p no:cacheprovider`
Result: exit code 1, 137 tests, 73 passed, 64 failed, 0 skipped.

| Group | Passed | Failed | First failure reported |
|---|---|---|---|
| Smoke | 9 | 0 | |
| deposit | 16 | 0 | |
| withdrawal | 16 | 0 | |
| transfer | 16 | 0 | |
| history_consistency | 16 | 0 | |
| insufficient_funds | 0 | 16 | rejected withdrawal: wrong balances |
| invalid_amount | 0 | 16 | rejected deposit: wrong balances (8), wrong history (8) |
| unknown_account | 0 | 16 | rejected transfer: wrong balances |
| repeat_operation | 0 | 16 | repeated deposit: wrong balances |

The 64 failures are not 64 bugs. They come from four behaviours that v0.1 openly does not implement: available-funds checks, amount checks, account checks and repeated-ID detection.

- Bank SHA-256: `fd02b688e684a82ae82fd0fabff2521f158a6b7afb441411abc4d0217ea04411`
- Catalog SHA-256: `89346a6c8d8026a452d01d9f51410b45857fd1b397da9f0adf12052d6f545eba`
