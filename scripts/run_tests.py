"""Controlled test runner: the only command Shaggy may execute.

Runs the trusted suite in tests/ against worktrees/<candidate>/src inside a
macOS sandbox (no network, no writes outside a temp folder, no home-directory
reads outside this project) and stores evidence in runs/<run_id>/.

Exit codes: 0 pass, 1 fail, 2 unknown (timeout, crash, case not exercised),
3 blocked (precondition missing; no evidence is written).

Suite contract: parametrize scenario tests with the catalog case ID as the
pytest ID. SCOOBY_CASE_ID and SCOOBY_CATALOG are set in the environment.
"""
import argparse
import datetime
import json
import os
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from evidence import NAME, PROTECTED, sha, tree_hash

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_SECONDS = 60
MAX_AFTER_RUNS = 2  # CLAUDE.md: max 2 repair attempts per case
SANDBOX = "/usr/bin/sandbox-exec"
# Candidate src goes LAST on sys.path so it cannot shadow pytest or the stdlib.
LAUNCH = "import sys, pytest; sys.path.append(sys.argv[1]); sys.exit(pytest.main(sys.argv[2:]))"


def blocked(reason):
    print(f"BLOCKED: {reason}")
    raise SystemExit(3)


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def profile(tmp):
    quote = lambda value: json.dumps(str(value))
    return "\n".join([
        "(version 1)", "(allow default)", "(deny network*)",
        "(deny file-write*)",
        f'(allow file-write* (subpath {quote(tmp)}) (literal "/dev/null"))',
        f"(deny file-read-data (subpath {quote(Path.home().resolve())}))",
        f"(allow file-read-data (subpath {quote(ROOT)}) (subpath {quote(tmp)}))",
        r'(deny file-read-data (regex #"/\.env($|\.)") (regex #"\.(pem|key)$"))',
    ])


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_SECONDS, TIMEOUT_SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (10_000_000, 10_000_000))


def execute(source, case_id, tmp):
    """Return (exit_code or None on timeout, output)."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp), "TMPDIR": str(tmp), "LANG": "en_US.UTF-8",
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
           "SCOOBY_CASE_ID": case_id, "SCOOBY_CATALOG": str(ROOT / "scenarios" / "catalog.json")}
    command = [SANDBOX, "-p", profile(tmp), sys.executable, "-I", "-B", "-c", LAUNCH, str(source),
               str(ROOT / "tests"), "-v", "-p", "no:cacheprovider", "--import-mode=importlib",
               f"--rootdir={ROOT / 'tests'}", f"--junitxml={tmp / 'junit.xml'}"]
    with open(tmp / "output.txt", "w+b") as log:
        process = subprocess.Popen(command, cwd=tmp, env=env, stdin=subprocess.DEVNULL, stdout=log,
                                   stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limits)
        try:
            code = process.wait(TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            code = None
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            process.wait()
        log.seek(0)
        return code, log.read()


def summarize(code, junit, case_id):
    """Return (outcome, counts). A pass needs exit 0 AND a report showing the case ran."""
    try:
        cases = list(ET.parse(junit).getroot().iter("testcase"))
    except (OSError, ET.ParseError):
        return "unknown", None
    bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    skipped = [c for c in cases if c.find("skipped") is not None]
    counts = {"total": len(cases), "failed": len(bad), "skipped": len(skipped)}
    exercised = any(f"[{case_id}]" in c.get("name", "") and c not in skipped for c in cases)
    if not exercised:
        return "unknown", counts
    if code == 1 and bad:
        return "fail", counts
    if code == 0 and not bad and not skipped:
        return "pass", counts
    return "unknown", counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--phase", required=True, choices=("before", "after"))
    args = parser.parse_args()

    if not NAME.fullmatch(args.candidate):
        blocked("invalid candidate name")
    if args.case not in {row["id"] for row in json.loads((ROOT / "scenarios/catalog.json").read_text())}:
        blocked("case is not in the catalog")
    if not Path(SANDBOX).exists():
        blocked("sandbox-exec is unavailable; refusing to run candidate code unsandboxed")
    worktree = ROOT / "worktrees" / args.candidate
    source = worktree / "src"
    if worktree.resolve() != worktree or not (worktree / ".git").is_file() or not source.is_dir() or source.is_symlink():
        blocked(f"worktrees/{args.candidate} is not a candidate git worktree with src/")
    if not list((ROOT / "tests").rglob("test_*.py")):
        blocked("no independent test suite in tests/")
    dirty = git("status", "--porcelain", "--untracked-files=all", "--", *PROTECTED)
    if dirty:
        blocked("verifier files are not committed and frozen:\n" + dirty)
    if args.phase == "after":
        used = 0
        for path in (ROOT / "runs").glob("*/result.json"):
            old = json.loads(path.read_text())
            used += (old["candidate"], old["case_id"], old["phase"]) == (args.candidate, args.case, "after")
        if used >= MAX_AFTER_RUNS:
            blocked(f"repair budget exhausted ({MAX_AFTER_RUNS} after runs)")
    try:
        candidate_hash = tree_hash(source)
    except ValueError as error:
        blocked(str(error))

    commit = git("rev-parse", "HEAD").strip()
    git("add", "-N", "--", "src", cwd=worktree)  # make new files visible in the diff
    diff = git("diff", "--no-ext-diff", "--no-textconv", commit, "--", "src", cwd=worktree).encode()
    started = datetime.datetime.now(datetime.timezone.utc)
    tmp = Path(tempfile.mkdtemp(prefix="scooby-")).resolve()
    try:
        code, output = execute(source, args.case, tmp)
        outcome, counts = summarize(code, tmp / "junit.xml", args.case)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if tree_hash(source) != candidate_hash:
        outcome = "unknown"

    run_id = f"{args.case}-{args.phase}-{started:%Y%m%dt%H%M%S}-{secrets.token_hex(3)}"
    folder = ROOT / "runs" / run_id
    folder.mkdir(parents=True)
    (folder / "output.txt").write_bytes(output)
    (folder / "candidate.diff").write_bytes(diff)
    result = {"run_id": run_id, "case_id": args.case, "candidate": args.candidate, "phase": args.phase,
              "outcome": outcome, "exit_code": code, "timed_out": code is None, "counts": counts,
              "started_at": started.isoformat(), "verifier_commit": commit,
              "candidate_sha256": candidate_hash, "output_sha256": sha(output), "diff_sha256": sha(diff)}
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    print(output.decode(errors="replace")[-8000:])
    raise SystemExit({"pass": 0, "fail": 1}.get(outcome, 2))


if __name__ == "__main__":
    main()
