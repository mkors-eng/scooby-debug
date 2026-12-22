# Run of show (Israel local time, Dec 22)
Source: the organizer's announcement of Dec 21, which replaced the agenda in the event description. Bring an ID for building security.

| Time | Organizer | Us |
|---|---|---|
| 16:00 | Doors open | Set up, log in to Islo, ask docs/ORGANIZER_QUESTIONS.md |
| 16:30 | Hack brief, arrive before this | Note the judging and deployment rules |
| 16:50 | Hack starts | Claude Code: prompts/01-build.md. Codex: prompts/06-codex-dashboard.md |
| 17:35 | | Checkpoint: one real case repaired and merged by the controller. If not, switch to prompts/02-run.md |
| 17:40 | | Merge the dashboard, connect it to real events |
| 18:00 | | Deploy: prompts/03-deploy.md, then smoke and STOP tests |
| 18:15 | | Record a run, fill in README.md and prompts/05-pitch.md. No new features |
| 18:30 | Hack ends | Everything merged and deployed |
| 19:00 | Winners announced, then winner presentations | Pitch ready |

Shown on the organizer's screen on Dec 22: submit through the QR code before 18:30. Judged on most exciting demo, most exciting factory line, most productive factory. So three repairs in a row now rank above visual polish.

Demo run: `--seed 46 --count 3` (invalid_amount-03, unknown_account-14, insufficient_funds-04), then `--seed 5` (repeat_operation-09). Each needs a different repair, so four repairs could take the full suite from 73 to 137 of 137. This is a target, not a result.

Only merged, deployed work counts. Judges give extra weight to how well the loop proves its own work. They may look at the repository without us, so README.md must explain the proof.

If behind, drop in this order: visual polish, live rerun, extra cases. Keep real evidence, the gate and deployment. Never fake a successful run.
