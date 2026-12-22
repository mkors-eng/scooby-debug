# Scooby-Debug | Hackathon starter
This is a preparation kit, NOT a completed application or a working autonomous factory.

## Tonight
1. Extract archive; create a new private personal GitHub repository (not an employer repo).
2. Install/check Git, Python 3.11+, Claude Code and GitHub authentication. Optionally Node 22+ if choosing React.
3. Run `python3 scripts/preflight.py` and `python3 scripts/generate_scenarios.py`.
4. Read docs/HACKATHON.md and docs/ARCHITECTURE.md. Review prompts and agent permissions.
5. `git init -b main`, `git add .`, `git commit -m "Prepare factory scaffold"`. Connect your own remote and push. Do not commit credentials.
6. Ask organizers whether prepared scaffolding is allowed and how their Islo environment handles deployments and CI. If prohibited, recreate only permitted pieces onsite.

## At the event
Open the repo with `claude`. Paste prompts/01-build.md. Then follow prompts/02-run.md and prompts/03-deploy.md. These are implementation instructions, not executable automation. The real factory, tests, dashboard and deployment must be built and tested onsite.

## Design choice
Python + pytest + Streamlit for the shortest path; use React only if the team already has a working starter. All bank data fictional. All challenges in a disposable local sandbox. No public traffic generation, real accounts or credentials.

Official event: https://luma.com/yg5azkns
Claude Code: https://code.claude.com/docs/en/sub-agents ; https://code.claude.com/docs/en/hooks ; https://code.claude.com/docs/en/permissions
