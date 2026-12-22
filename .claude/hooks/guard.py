"""PreToolUse / SubagentStop policy for the six project agents.

Claude Code runs this outside the model, so an agent cannot talk its way past
it. Exit 2 blocks the call. Sessions and agents not named below are untouched:
the human's own session is trusted.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
from evidence import evaluate  # noqa: E402

READ = {"Read", "Glob", "Grep"}
TOOLS = {
    "fred": READ | {"Agent"},
    "velma": READ,
    "daphne": READ | {"Edit", "Write"},
    "shaggy": {"Read", "Bash"},
    "scooby": READ,
    "phantom": READ,
}
CREW = set(TOOLS) - {"fred"}
RUNNER = re.compile(
    r"python3 scripts/run_tests\.py --candidate [a-z0-9][a-z0-9_-]{0,39}"
    r" --case [a-z0-9][a-z0-9_-]{0,39} --phase (before|after)"
)
SECRET = re.compile(r"(^|/)(\.env(\.[^/]*)?|\.git|[^/]*\.(pem|key))(/|$)", re.I)
REPORT = re.compile(r"\s*VERDICT: (PASS|FAIL|UNKNOWN)\nEVIDENCE: (NONE|(\S+) (\S+))(\n|$)")


def deny(reason):
    print(f"Blocked by project guard: {reason}", file=sys.stderr)
    raise SystemExit(2)


def resolve(value, cwd):
    return (Path(cwd) / Path(value).expanduser()).resolve()


def check_report(text):
    match = REPORT.match(text or "")
    if not match:
        deny("start the report with 'VERDICT: PASS|FAIL|UNKNOWN' and then "
             "'EVIDENCE: <before_run_id> <after_run_id>' or 'EVIDENCE: NONE'. Without evidence the verdict is UNKNOWN.")
    claim = match[1]
    if claim == "UNKNOWN":
        return
    actual, reason = evaluate(ROOT, match[3], match[4]) if match[3] else ("UNKNOWN", "no evidence cited")
    if claim != actual:
        deny(f"verdict {claim} is not supported; the evidence gives {actual} ({reason}). Report {actual}.")


def handed_back(transcript):
    """True if the report already went through SubagentHandback, which is checked on its own."""
    try:
        for line in Path(transcript).read_text().splitlines():
            content = (json.loads(line).get("message") or {}).get("content")
            if isinstance(content, list) and any(
                b.get("type") == "tool_use" and b.get("name") == "SubagentHandback" for b in content if isinstance(b, dict)
            ):
                return True
    except (OSError, ValueError, AttributeError):
        pass
    return False


def main():
    event = json.load(sys.stdin)
    agent = event.get("agent_type")
    if agent not in TOOLS:
        return
    if event["hook_event_name"] == "SubagentStop":
        if agent == "scooby" and not handed_back(event.get("agent_transcript_path") or ""):
            check_report(event.get("last_assistant_message"))
        return

    tool, args, cwd = event["tool_name"], event["tool_input"], event["cwd"]
    if tool == "SubagentHandback":
        if agent == "scooby":
            check_report(args.get("message"))
        return
    if tool not in TOOLS[agent]:
        deny(f"{agent} may not use {tool}")
    if tool == "Agent":
        if args.get("subagent_type") not in CREW:
            deny(f"fred may only delegate to {', '.join(sorted(CREW))}")
    elif tool == "Bash":
        if not RUNNER.fullmatch(args.get("command", "")) or resolve(cwd, "/") != ROOT:
            deny("only 'python3 scripts/run_tests.py --candidate NAME --case ID --phase before|after' "
                 "from the project root is allowed")
        if args.get("dangerouslyDisableSandbox") or args.get("run_in_background"):
            deny("the test runner must run in the foreground with default sandbox settings")
    else:
        targets = [args.get("file_path") or args.get("path") or cwd]
        if tool == "Glob":
            pattern = args.get("pattern", "")
            if ".." in Path(pattern).parts or pattern.startswith("~"):
                deny("glob pattern leaves the project")
            if pattern.startswith("/"):
                targets.append(re.split(r"[*?\[{]", pattern)[0])
        for value in targets:
            path = resolve(value, cwd)
            if path != ROOT and ROOT not in path.parents:
                deny(f"{path} is outside the project")
            relative = path.relative_to(ROOT)
            if SECRET.search(relative.as_posix()):
                deny(f"{relative} is a protected secret or git path")
            if tool in {"Edit", "Write"}:
                parts = relative.parts
                if len(parts) < 4 or parts[0] != "worktrees" or parts[2] != "src":
                    deny(f"daphne may only write worktrees/<candidate>/src/**, not {relative}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except BaseException as error:  # fail closed
        deny(f"guard error: {error!r}")
