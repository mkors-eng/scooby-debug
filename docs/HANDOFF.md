# Handoff for a new Claude Code session
Read this first, then CLAUDE.md. Talk to the user in Russian, briefly. Everything in the repository stays in English.

**Done:** bank v0.1, 137 tests (64 fail by design of an openly limited baseline, see reports/baseline_v0.1.md), runner, evidence verdict, guard hook, six agents. Two full repairs run by Fred passed on the first attempt (152 s and 98 s).
**Not done:** controller, automatic merge, START/STOP, dashboard, deployment. These are for the event.

- Work branch: `prep/bank-baseline`. `main` does not have the bank yet; merge only when the user says so.
- Finished repairs are archived on local branches `rehearsal/*`. Do not check them out or copy from them: the agents must solve the cases themselves.
- Do not repair the bank by hand. The four missing behaviours are the demo material.
- Islo: account ready, the GitHub app can access only this repository. On its Linux machine the runner refuses to run (no `sandbox-exec`) and Claude Code did not answer. Run the loop on the Mac. Islo can share a port through a public link.
- Commit as the configured Git user; ask before changing it.
- Codex builds only the dashboard, in a separate folder. See prompts/06-codex-dashboard.md.
- Plan and times: docs/HACKATHON.md. Start with prompts/01-build.md.
