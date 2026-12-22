# 6. Codex: build the dashboard in parallel
Setup, once, from the project folder:

    git worktree add ../scooby-debug-codex -b ui/dashboard

Open the folder `scooby-debug-codex` in Codex and paste everything below the line.

---
Read AGENTS.md, docs/DESIGN.md, docs/mockup.html and prompts/04-ui.md. Build `factory/dashboard.py` as described there. The controller does not exist in your folder yet, so read the data folder from the environment variable `SCOOBY_RUNS` (default `runs`) and develop against `docs/sample_runs`, which has the same format. Show a visible SAMPLE DATA label whenever the folder contains a file named `SAMPLE`.

Run it with:

    SCOOBY_RUNS=docs/sample_runs ../scooby-debug/.venv/bin/streamlit run factory/dashboard.py --server.address 127.0.0.1

Check three states: the sample folder, an empty folder and a half-finished run (cut the last lines of a copy of events.jsonl). Commit when all three work, then list the changed files.

---
Before merging, from the project folder, confirm that Codex changed only the dashboard. This must print nothing:

    git diff --name-only HEAD...ui/dashboard -- . ':!factory/dashboard.py' ':!factory/dashboard_assets'

Then: `git merge ui/dashboard`.
