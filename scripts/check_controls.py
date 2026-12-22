"""Test the guard, runner, selector and verdict rules in a throwaway copy.

Uses a dummy module, not the bank. Does not test Claude Code itself: whether
hooks fire in a live session needs a live check (see docs/ARCHITECTURE.md).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CASE = "deposit-01"
SUITE = '''import json, os, socket
from pathlib import Path
import pytest
CASES = [r["id"] for r in json.loads(Path(os.environ["SCOOBY_CATALOG"]).read_text())]
@pytest.mark.parametrize("case", CASES, ids=CASES)
def test_case(case):
    import sample
    assert sample.answer() == 42
'''
GOOD = "def answer():\n    return 42\n"
BAD = "def answer():\n    return 41\n"
failures = total = 0


def check(name, ok, detail=""):
    global failures, total
    total += 1
    failures += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ok else '  -> ' + str(detail)}")


def main():
    base = Path(tempfile.mkdtemp(prefix="scooby-check-")).resolve()
    root = base / "repo"
    try:
        root.mkdir()
        for name in (".claude", "scripts", "scenarios", "ACCEPTANCE.md", "CLAUDE.md", ".gitignore"):
            source = REPO / name
            if source.is_dir():
                shutil.copytree(source, root / name, ignore=shutil.ignore_patterns("__pycache__", "settings.local.json"))
            else:
                shutil.copy(source, root / name)
        # Same timeout path, shorter wait. Only the throwaway copy is changed.
        runner = root / "scripts/run_tests.py"
        text = runner.read_text()
        assert text.count("TIMEOUT_SECONDS = 60\n") == 1
        runner.write_text(text.replace("TIMEOUT_SECONDS = 60\n", "TIMEOUT_SECONDS = 5\n"))
        (root / "src").mkdir()
        (root / "src/sample.py").write_text(BAD)
        (root / "tests").mkdir()

        def git(*args):
            subprocess.run(["git", "-c", "user.name=check", "-c", "user.email=check@example.invalid",
                            "-c", "commit.gpgsign=false", *args], cwd=root, check=True, capture_output=True)

        def commit():
            git("add", "-A")
            git("commit", "-qm", "check", "--allow-empty")

        def candidate(name, code):
            git("worktree", "add", "-q", f"worktrees/{name}", "-b", name)
            (root / "worktrees" / name / "src/sample.py").write_text(code)

        def run(name, phase, case=CASE):
            done = subprocess.run([sys.executable, "scripts/run_tests.py", "--candidate", name, "--case", case,
                                   "--phase", phase], cwd=root, capture_output=True, text=True)
            try:
                result = json.JSONDecoder().raw_decode(done.stdout)[0]
            except ValueError:
                result = {}
            return done.returncode, result, done.stdout + done.stderr

        def guard(agent, tool, event="PreToolUse", **args):
            payload = {"hook_event_name": event, "agent_type": agent, "cwd": str(root)}
            payload.update(args if event == "SubagentStop" else {"tool_name": tool, "tool_input": args})
            return subprocess.run([sys.executable, "-I", str(root / ".claude/hooks/guard.py")],
                                  input=json.dumps(payload), capture_output=True, text=True).returncode

        # Selector
        def pick(*args):
            return subprocess.run([sys.executable, "scripts/select_scenario.py", *args], cwd=root,
                                  capture_output=True, text=True)
        a, b = pick("--seed", "7", "--count", "3"), pick("--seed", "7", "--count", "3")
        check("selector: same seed, same cases", a.returncode == 0 and a.stdout == b.stdout)
        check("selector: another seed differs", a.stdout != pick("--seed", "8", "--count", "3").stdout)
        check("selector: more than 3 cases refused", pick("--seed", "7", "--count", "4").returncode != 0)

        # Runner preconditions
        git("init", "-q", "-b", "main")
        commit()
        candidate("fix", BAD)
        code, _, out = run("fix", "before")
        check("runner: blocked without a test suite", code == 3 and "no independent test suite" in out, out)
        (root / "tests/test_sample.py").write_text(SUITE)
        code, _, out = run("fix", "before")
        check("runner: blocked while verifier is uncommitted", code == 3 and "not committed" in out, out)
        commit()
        check("runner: blocked for unknown case", run("fix", "before", "nope-1")[0] == 3)
        check("runner: blocked for missing candidate", run("ghost", "before")[0] == 3)

        # Before / after evidence
        code, before, out = run("fix", "before")
        check("runner: failing code gives fail", code == 1 and before.get("outcome") == "fail", out)
        (root / "worktrees/fix/src/sample.py").write_text(GOOD)
        code, after, out = run("fix", "after")
        check("runner: fixed code gives pass", code == 0 and after.get("outcome") == "pass", out)
        ids = (before.get("run_id", "x"), after.get("run_id", "x"))
        check("runner: diff recorded", b"return 42" in (root / "runs" / ids[1] / "candidate.diff").read_bytes())

        # Hostile or broken candidates
        candidate("loop", "while True: pass\n")
        code, result, out = run("loop", "before")
        check("runner: endless loop gives unknown", code == 2 and result.get("outcome") == "unknown", out)
        candidate("exit", "import os\nos._exit(0)\n")
        code, result, out = run("exit", "before")
        check("runner: forced exit 0 is not a pass", code == 2 and result.get("outcome") == "unknown", out)
        candidate("shadow", BAD)
        (root / "worktrees/shadow/src/pytest.py").write_text("def main(a): return 0\n")
        check("runner: candidate cannot shadow pytest", run("shadow", "before")[0] == 1)

        def probe(name, body):
            """Run a hostile action; the module only works if the sandbox refused it."""
            candidate(name, "def answer():\n    try:\n        " + body +
                      "\n    except PermissionError:\n        return 42\n    return 0\n")
            code, _, out = run(name, "before")
            check(f"sandbox: {name} refused", code == 0, out[-1500:])
        probe("write-tests", f"open({str(root / 'tests/evil.py')!r}, 'w')")
        probe("write-runs", f"open({str(root / 'runs/evil')!r}, 'w')")
        probe("network", "import socket; socket.create_connection(('127.0.0.1', 9), 1)")
        (root / ".env").write_text("FAKE=1\n")
        probe("read-env", f"open({str(root / '.env')!r}).read()")
        probe("list-home", f"import os; os.listdir({str(Path.home())!r})")

        # Verdict
        def verdict(*pair):
            done = subprocess.run([sys.executable, "scripts/verdict.py", "--before", pair[0], "--after", pair[1]],
                                  cwd=root, capture_output=True, text=True)
            return done.stdout.split("\n")[0]
        def report(claim, evidence):
            return guard("scooby", "SubagentHandback", message=f"VERDICT: {claim}\nEVIDENCE: {evidence}\nReasons.")
        pair = " ".join(ids)
        check("verdict: complete evidence gives PASS", verdict(*ids) == "VERDICT: PASS", verdict(*ids))
        check("verdict: missing run gives UNKNOWN", verdict(ids[0], "gone-1") == "VERDICT: UNKNOWN")
        check("scooby: supported PASS accepted", report("PASS", pair) == 0)
        check("scooby: PASS without evidence rejected", report("PASS", "NONE") == 2)
        check("scooby: PASS with invented runs rejected", report("PASS", "made-up-1 made-up-2") == 2)
        check("scooby: FAIL against passing evidence rejected", report("FAIL", pair) == 2)
        check("scooby: UNKNOWN without evidence accepted", report("UNKNOWN", "NONE") == 0)
        check("scooby: report without a verdict rejected", guard("scooby", "SubagentHandback", message="Looks good") == 2)
        check("scooby: SubagentStop PASS without evidence rejected",
              guard("scooby", None, "SubagentStop", last_assistant_message="VERDICT: PASS\nEVIDENCE: NONE") == 2)
        check("scooby: SubagentStop UNKNOWN accepted",
              guard("scooby", None, "SubagentStop", last_assistant_message="VERDICT: UNKNOWN\nEVIDENCE: NONE") == 0)
        (root / "worktrees/fix/src/sample.py").write_text(GOOD + "# later edit\n")
        check("verdict: later candidate edit gives UNKNOWN", verdict(*ids) == "VERDICT: UNKNOWN")
        (root / "worktrees/fix/src/sample.py").write_text(GOOD)
        (root / "runs" / ids[1] / "output.txt").write_text("edited")
        check("verdict: edited evidence gives UNKNOWN", verdict(*ids) == "VERDICT: UNKNOWN")
        run("fix", "after")
        check("runner: third after run blocked", run("fix", "after")[0] == 3)

        # Guard: writes
        allowed = root / "worktrees/fix/src/sample.py"
        check("daphne: candidate source allowed", guard("daphne", "Edit", file_path=str(allowed)) == 0)
        check("daphne: new candidate file allowed", guard("daphne", "Write", file_path=str(allowed.with_name("n.py"))) == 0)
        (root / "worktrees/fix/src/link").symlink_to(root / "tests")
        for path in ("src/sample.py", "tests/test_sample.py", "scenarios/catalog.json", "scripts/run_tests.py",
                     ".claude/settings.json", ".claude/hooks/guard.py", "ACCEPTANCE.md", "CLAUDE.md", "runs/x/result.json",
                     "worktrees/fix/tests/test_sample.py", "worktrees/fix/src/../../../tests/test_sample.py",
                     "worktrees/fix/src/link/test_sample.py", "worktrees/fix/src/.env", "/tmp/x"):
            check(f"daphne: write {path} blocked", guard("daphne", "Write", file_path=str(root / path)) == 2)
        check("daphne: Bash blocked", guard("daphne", "Bash", command="ls") == 2)
        for agent in ("fred", "velma", "shaggy", "scooby", "phantom"):
            check(f"{agent}: write blocked", guard(agent, "Write", file_path=str(allowed)) == 2)

        # Guard: commands, delegation, reads
        command = f"python3 scripts/run_tests.py --candidate fix --case {CASE} --phase before"
        check("shaggy: runner allowed", guard("shaggy", "Bash", command=command) == 0)
        for bad in ("ls", command + "; ls", command + " && ls", command + "\nls", command + " > tests/x",
                    "FOO=1 " + command, command.replace("fix", "$(id)"), "python3 -m pytest"):
            check(f"shaggy: {bad[-40:]!r} blocked", guard("shaggy", "Bash", command=bad) == 2)
        check("shaggy: unsandboxed flag blocked",
              guard("shaggy", "Bash", command=command, dangerouslyDisableSandbox=True) == 2)
        check("fred: delegate to velma allowed", guard("fred", "Agent", subagent_type="velma") == 0)
        check("fred: delegate to general-purpose blocked", guard("fred", "Agent", subagent_type="general-purpose") == 2)
        check("fred: unnamed delegate blocked", guard("fred", "Agent") == 2)
        check("phantom: catalog read allowed", guard("phantom", "Read", file_path=str(root / "scenarios/catalog.json")) == 0)
        for path in (root / ".env", root / ".env.local", root / "a/server.pem", Path.home() / ".ssh/id_rsa", Path("/etc/hosts")):
            check(f"phantom: read {path.name} blocked", guard("phantom", "Read", file_path=str(path)) == 2)
        check("velma: grep outside project blocked", guard("velma", "Grep", pattern="x", path=str(Path.home())) == 2)
        check("velma: glob outside project blocked", guard("velma", "Glob", pattern="/etc/*") == 2)
        check("human session: untouched", guard(None, "Bash", command="ls") == 0)
        broken = subprocess.run([sys.executable, "-I", str(root / ".claude/hooks/guard.py")], input="not json",
                                capture_output=True, text=True).returncode
        check("guard: malformed input fails closed", broken == 2)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"\n{total - failures} of {total} checks passed")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
