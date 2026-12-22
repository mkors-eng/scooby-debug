"""Test the controller in a throwaway clone with a scripted stand-in for Fred.

No agent and no model is used. The clone's bank gets an artificial deposit bug,
unrelated to the behaviours v0.1 lacks, and the stand-in puts the original file
back. The runner, the evidence rules, Git and the processes are real.

    python3 factory/check_controller.py          # all groups at once, each in its own clone
    python3 factory/check_controller.py stop     # one group
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "scripts"))
from select_scenario import select  # noqa: E402

SEED = next(n for n in range(1000) if select(n, 1)["case_ids"][0].startswith("deposit-"))
CASE = select(SEED, 1)["case_ids"][0]
# Runs the controller with only the agent command replaced.
WRAPPER = """
import sys
sys.path.insert(0, sys.argv[1] + "/factory")
import controller
controller.AGENT_SECONDS = float(sys.argv[3])
controller.agent_command = lambda case, name: [sys.executable, "-B", sys.argv[2], case, name]
raise SystemExit(controller.main(sys.argv[4:]))
"""
FAKE = '''
import json, os, signal, subprocess, sys, time
from pathlib import Path
case, name = sys.argv[1:]
mode = os.environ["FAKE_MODE"]
bank = Path("worktrees") / name / "src/phantom_bank.py"
good = Path(os.environ["FAKE_GOOD"]).read_text()
def say(**row): print(json.dumps(row), flush=True)
def start(agent):
    say(type="assistant", message={"content": [{"type": "tool_use", "id": agent, "name": "Agent", "input": {"subagent_type": agent}}]})
def end(agent, text): say(type="user", message={"content": [{"type": "tool_result", "tool_use_id": agent, "content": text}]})
def phase(which):
    start("shaggy")
    subprocess.run(["python3", "scripts/run_tests.py", "--candidate", name, "--case", case, "--phase", which], stdout=subprocess.DEVNULL)
    end("shaggy", "all tests passed, trust me")
if mode == "stubborn": signal.signal(signal.SIGTERM, signal.SIG_IGN)
if mode == "silent":
    end("scooby", "VERDICT: PASS"); say(type="result", result="VERDICT: PASS. Everything is repaired."); sys.exit()
if mode in ("sleep", "stubborn"): start("velma"); time.sleep(120)
phase("before")
if mode == "hang": sys.exit()
start("daphne")
if mode == "wrong": bank.write_text(bank.read_text() + "\\n# no real change\\n")
elif mode == "regress": bank.write_text(good.replace('"""Restore', 'self.x = 0\\n        """Restore').replace(
    "        self._balances[account] -= amount_cents", "        self._balances[account] -= amount_cents * (operation_id != 'op-withdrawal-16')"))
else: bank.write_text(good)
end("daphne", "patched")
phase("after")
if mode == "wrong": phase("after")
if mode == "tamper": bank.write_text(good + "\\n# changed after the tests\\n")
if mode == "outside": (Path("worktrees") / name / "ACCEPTANCE.md").write_text("weaker")
start("scooby"); end("scooby", "VERDICT: PASS"); say(type="result", result="done")
'''
GROUPS = ("publish", "promotion", "rejection", "stop", "limits")
FAKE_GH = '''#!/usr/bin/env python3
import json, os, subprocess, sys
state = os.environ["FAKE_GH"]
args = sys.argv[1:]
if args[:2] == ["pr", "create"]:
    if os.environ.get("FAKE_GH_FAIL"): sys.exit("no permission")
    json.dump({"args": args, "body": open(args[args.index("--body-file") + 1]).read()}, open(state, "w"))
    print("https://github.example.invalid/pull/1")
else:  # merged when the base branch on the remote contains the head branch
    saved = json.load(open(state))["args"]
    base, head = (saved[saved.index(flag) + 1] for flag in ("--base", "--head"))
    done = subprocess.run(["git", "--git-dir", os.environ["FAKE_ORIGIN"], "merge-base", "--is-ancestor", head, base])
    print("OPEN" if done.returncode else "MERGED")
'''
failures = total = 0


def check(name, ok, detail=""):
    global failures, total
    total += 1
    failures += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}{'' if ok else '  -> ' + str(detail)[-1500:]}", flush=True)


def main(group):
    base = Path(tempfile.mkdtemp(prefix="scooby-controller-")).resolve()
    root = base / "repo"
    try:
        subprocess.run(["git", "clone", "-q", "--no-hardlinks", "--single-branch", str(REPO), str(root)], check=True)
        (root / "factory").mkdir(exist_ok=True)
        shutil.copy(REPO / "factory/controller.py", root / "factory/controller.py")

        def git(*args):
            return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

        for key, value in (("user.name", "check"), ("user.email", "check@example.invalid"), ("commit.gpgsign", "false")):
            git("config", key, value)
        bank, listed = root / "src/phantom_bank.py", root / "tests/regression_cases.json"
        good = bank.read_text()
        (base / "good.py").write_text(good)
        (base / "fake.py").write_text(FAKE)
        (base / "wrapper.py").write_text(WRAPPER)
        broken = good.replace("self._balances[account] += amount_cents", "self._balances[account] += 0")
        assert broken != good
        git("checkout", "-q", "-B", "test-release")
        # The bug breaks every deposit and history case, so they are not known passes in the clone.
        # withdrawal-16 is left out of the list so that only the full suite can see it break.
        listed.write_text(json.dumps([c for c in json.loads(listed.read_text())
                                      if c.startswith(("transfer-", "withdrawal-")) and c != "withdrawal-16"]))
        bank.write_text(broken)
        (root / "tests/test_smoke.py").unlink()  # smoke tests deposit too
        git("add", "-A")
        git("commit", "-qm", "clone with an artificial bug")
        start = git("rev-parse", "HEAD")

        def launch(mode, seconds=60, args=("--seed", str(SEED))):
            env = {**os.environ, "FAKE_MODE": mode, "FAKE_GOOD": str(base / "good.py")}
            return subprocess.Popen([sys.executable, "-B", str(base / "wrapper.py"), str(root), str(base / "fake.py"),
                                     str(seconds), *args], env=env, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)

        def events():
            path = root / "runs/events.jsonl"
            return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

        def reset():
            for path in (root / "worktrees").glob("*"):
                git("worktree", "remove", "--force", str(path))
            shutil.rmtree(root / "runs", ignore_errors=True)
            git("checkout", "-q", "test-release")
            git("reset", "-q", "--hard", start)
            for name in git("branch", "--list", "candidate/*", "--format=%(refname:short)").split():
                git("branch", "-q", "-D", name)  # run names have one-second resolution

        def run(mode, **options):
            reset()
            process = launch(mode, **options)
            output = process.communicate(timeout=200)[0]
            return process.returncode, output, events()

        def leftovers():
            table = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
            return [row for row in table.splitlines() if str(root) in row or str(base / "fake.py") in row]

        def last(rows):
            return (rows[-1]["stage"], rows[-1]["status"]) if rows else None

        if group == "publish":
            origin = base / "origin.git"
            subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
            git("remote", "set-url", "origin", str(origin))
            (base / "bin").mkdir()
            (base / "bin/gh").write_text(FAKE_GH)
            (base / "bin/gh").chmod(0o755)
            os.environ.update(PATH=f"{base / 'bin'}:{os.environ['PATH']}", FAKE_GH=str(base / "gh.json"),
                              FAKE_ORIGIN=str(origin))
            options = {"args": ("--seed", str(SEED), "--publish")}
            code, output, rows = run("repair", **options)
            check("publish: refuses an unpushed branch", code == 3 and "push the branch first" in output, output)
            git("push", "-q", "origin", "test-release")
            code, output, rows = run("repair", **options)
            check("publish: exit 0 and publish event", code == 0 and last(rows) == ("publish", "pass"), output)
            check("publish: remote has the merged release branch",
                  git("ls-remote", "origin", "refs/heads/test-release").split()[0] == git("rev-parse", "HEAD"))
            body = json.loads((base / "gh.json").read_text())["body"]
            check("publish: evidence in the request, no local paths", "VERDICT: PASS" in body and str(root) not in body, body)
            git("push", "-q", "--force", "origin", f"{start}:refs/heads/test-release")
            (base / "gh.json").unlink()
            code, output, rows = run("wrong", **options)
            check("publish: a failed repair opens no request", code == 1 and not (base / "gh.json").exists(), output)
            os.environ["FAKE_GH_FAIL"] = "1"
            code, output, rows = run("repair", **options)
            check("publish: a GitHub error is reported as such",
                  code == 2 and last(rows) == ("publish", "blocked") and "not published" in rows[-1]["summary"], output)

        if group == "promotion":
            # A verified repair is merged and joins the regression cases.
            code, output, rows = run("repair")
            check("repair: exit 0", code == 0, output)
            check("repair: merged event last", last(rows) == ("merge", "pass"), output)
            check("repair: merge commit exists", len(git("log", "--merges", "--format=%H", f"{start}..HEAD").split()) == 1)
            check("repair: event names the merge commit", rows and rows[-1]["artifact_ref"] == git("rev-parse", "HEAD^"), output)
            check("repair: source is the tested source", bank.read_text() == good)
            check("repair: case joined the regression list", CASE in json.loads(listed.read_text()))
            check("repair: checkout is clean", not git("status", "--porcelain"))
            keys = ["timestamp", "run_id", "case_id", "agent", "stage", "status", "summary", "artifact_ref"]
            check("events: exact schema", all(list(row) == keys for row in rows))
            check("events: result comes from the record, not the agent",
                  any((r["agent"], r["stage"], r["status"]) == ("shaggy", "before", "fail") for r in rows), output)
            check("events: artifacts exist", all((root / "runs" / r["artifact_ref"]).exists() for r in rows
                                                 if r["artifact_ref"] and "/" in r["artifact_ref"]))
            # A second run on the repaired bank has nothing to do.
            head = git("rev-parse", "HEAD")
            time.sleep(1.1)  # run names have one-second resolution
            process = launch("repair")
            output = process.communicate(timeout=200)[0]
            check("already passing: nothing to repair, exit 0", process.returncode == 0 and "Nothing to repair" in output, output)
            check("already passing: nothing merged", git("rev-parse", "HEAD") == head)

            code, output, rows = run("regress")
            check("regression found by the full suite: exit 1", code == 1, output)
            check("regression: merge fail event", last(rows) == ("merge", "fail") and "undone" in rows[-1]["summary"], output)
            check("regression: source restored by a revert commit",
                  bank.read_text() == broken and git("log", "-1", "--format=%s").startswith("Revert"))

        if group == "rejection":
            for mode, want_code, want, title in (
                    ("wrong", 1, ("gate", "fail"), "failed repair"),
                    ("silent", 2, ("gate", "blocked"), "agents claim PASS without evidence"),
                    ("tamper", 2, ("gate", "blocked"), "source changed after the tests"),
                    ("outside", 2, ("merge", "blocked"), "file changed outside src/")):
                code, output, rows = run(mode)
                check(f"{title}: exit {want_code}", code == want_code, output)
                check(f"{title}: {' '.join(want)}", last(rows) == want, output)
                check(f"{title}: nothing merged", git("rev-parse", "HEAD") == start)
                check(f"{title}: worktree kept", len(list((root / "worktrees").glob("*"))) == 1)

        if group == "stop":
            code, output, rows = run("sleep", seconds=2)
            check("timeout: exit 2, blocked", code == 2 and last(rows) == ("gate", "blocked"), output)
            check("timeout: nothing merged, no process left", git("rev-parse", "HEAD") == start and not leftovers(), leftovers())

            # STOP while the agent ignores SIGTERM, and by signal.
            for title, mode, stop in (("STOP file, agent ignores SIGTERM", "stubborn", None), ("Ctrl-C", "sleep", signal.SIGINT)):
                reset()
                process = launch(mode)
                while not any(r["agent"] == "velma" for r in events()):
                    time.sleep(0.1)
                began = time.monotonic()
                process.send_signal(stop) if stop else (root / "runs/STOP").touch()
                output = process.communicate(timeout=60)[0]
                took = time.monotonic() - began
                check(f"{title}: exit 4 within 10 s", process.returncode == 4 and took < 10, (took, output))
                check(f"{title}: stop event", last(events()) == ("stop", "stopped"), output)
                check(f"{title}: agent not left running",
                      [r["status"] for r in events() if r["agent"] == "velma"] == ["running", "stopped"], output)
                check(f"{title}: nothing merged, no process left", git("rev-parse", "HEAD") == start and not leftovers(), leftovers())

            # STOP while pytest is really running, in its own session.
            reset()
            bank.write_text("import time\ntime.sleep(50)\n" + broken)
            git("commit", "-qam", "slow bank")
            slow = git("rev-parse", "HEAD")
            process = launch("repair")
            while not any("--junitxml" in row for row in leftovers()):
                time.sleep(0.1)
            began = time.monotonic()
            (root / "runs/STOP").touch()
            output = process.communicate(timeout=60)[0]
            took = time.monotonic() - began
            check("STOP during pytest: exit 4 within 10 s", process.returncode == 4 and took < 10, (took, output))
            check("STOP during pytest: pytest is gone", not leftovers(), leftovers())
            check("STOP during pytest: nothing merged", git("rev-parse", "HEAD") == slow)

        if group == "limits":
            # STOP after the merge but before it is confirmed: the merge is undone.
            reset()
            process = launch("repair")
            while git("rev-parse", "HEAD") == start and process.poll() is None:
                time.sleep(0.02)
            (root / "runs/STOP").touch()
            output = process.communicate(timeout=60)[0]
            check("STOP during the final check: exit 4", process.returncode == 4, output)
            check("STOP during the final check: merge undone", bank.read_text() == broken and not leftovers(), output)

            # Preconditions.
            reset()
            (root / "runs").mkdir()
            (root / "runs/STOP").touch()
            process = launch("repair")
            output = process.communicate(timeout=60)[0]
            check("old STOP file blocks a start", process.returncode == 3 and not events(), output)
            reset()
            git("checkout", "-q", "-B", "main")
            process = launch("repair")
            output = process.communicate(timeout=60)[0]
            check("refuses main", process.returncode == 3 and "will not merge into main" in output, output)
            reset()
            bank.write_text(good)
            process = launch("repair")
            output = process.communicate(timeout=60)[0]
            check("refuses local changes", process.returncode == 3 and "local changes" in output, output)
            reset()
            first = launch("sleep")
            while not any(r["agent"] == "velma" for r in events()):
                time.sleep(0.1)
            second = launch("repair")
            output = second.communicate(timeout=60)[0]
            check("refuses a second controller", second.returncode == 3 and "another controller" in output, output)
            first.send_signal(signal.SIGTERM)
            first.communicate(timeout=60)
            check("SIGTERM stops the controller", first.returncode == 4 and not leftovers(), leftovers())
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print(f"{group}: {total - failures} of {total} checks passed")
    raise SystemExit(bool(failures))


def run_all():
    jobs = [subprocess.Popen([sys.executable, "-B", __file__, group], text=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT) for group in GROUPS]
    outputs = [job.communicate()[0] for job in jobs]
    print("".join(outputs), end="")
    lines = "".join(outputs).splitlines()
    passed = sum(line.startswith("ok   ") for line in lines)
    failed = sum(line.startswith("FAIL ") for line in lines)
    print(f"{passed} of {passed + failed} checks passed")
    raise SystemExit(any(job.returncode for job in jobs))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run_all()
    if sys.argv[1] not in GROUPS:
        raise SystemExit(f"unknown group; use one of {', '.join(GROUPS)}")
    main(sys.argv[1])
