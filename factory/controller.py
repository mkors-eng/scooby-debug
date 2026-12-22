"""Deterministic repair-loop controller. No agent decides anything here.

    python3 factory/controller.py --seed N [--count 1..3] [--publish]
    touch runs/STOP        # stop it (Ctrl-C does the same)

For each selected case: create a candidate worktree, let Fred's crew work on
it, then decide from recorded evidence alone. Only a PASS from
scripts/evidence.py is merged into the checked-out branch, and the merge is
undone if the full suite shows that anything which passed before now fails.
With --publish, each merged repair also becomes a GitHub pull request with its
evidence, and the release branch is pushed, which marks the request as merged.

Exit codes: 0 every case was merged or needed no repair, 1 a case failed,
2 a case is unknown (timeout, missing evidence), 3 refused to start, 4 stopped.
"""
import argparse
import datetime
import fcntl
import json
import os
import signal
import subprocess
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
from evidence import evaluate, tree_hash  # noqa: E402
from select_scenario import MAX_CASES, select  # noqa: E402

RUNS = ROOT / "runs"
STOP = RUNS / "STOP"
AGENT_SECONDS = 600
PUBLISH_SECONDS = 60  # per GitHub command
SUITE_SECONDS = 90  # the runner's own limit is 60
TERM_SECONDS = 3  # grace between SIGTERM and SIGKILL; STOP must finish within 10 s
POLL_SECONDS = 0.25
FORBIDDEN_BRANCHES = {"main", "master"}
REGRESSIONS = "tests/regression_cases.json"
STAGES = {"phantom": "describe", "velma": "diagnose", "daphne": "patch", "scooby": "review"}
# Runs the whole trusted suite with the runner's sandbox: an empty case ID selects every case.
FULL_SUITE = """
import json, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from run_tests import execute
tmp = Path(tempfile.mkdtemp(prefix="scooby-")).resolve()
try:
    code, output = execute(Path(sys.argv[2]), "", tmp)
    Path(sys.argv[3] + ".txt").write_bytes(output)
    if (tmp / "junit.xml").exists():
        shutil.copy(tmp / "junit.xml", sys.argv[3] + ".xml")
    Path(sys.argv[3] + ".code").write_text(json.dumps(code))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
"""


class Stopped(Exception):
    """STOP was requested."""


class Refused(Exception):
    """A precondition is missing; the run must not continue."""


class Blocked(Exception):
    """The case has no trustworthy result (UNKNOWN)."""


class Failed(Exception):
    """The case has a trustworthy negative result."""


def agent_command(case_id, candidate):
    return ["claude", "--agent", "fred", "-p", "--no-session-persistence", "--output-format", "stream-json",
            "--verbose", f"Start a repair run. case: {case_id}. candidate: {candidate}."]


def git(*args, cwd=ROOT):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          start_new_session=True)  # Ctrl-C must not interrupt a merge or a revert
    if done.returncode:
        raise Refused(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()[:300]}")
    return done.stdout.strip()


def process_table():
    """Map pid -> (parent pid, start time). The start time guards against pid reuse."""
    table = {}
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,stat=,lstart="], capture_output=True, text=True,
                         start_new_session=True).stdout
    for line in out.splitlines():
        pid, parent, state, started = line.split(None, 3)
        if not state.startswith("Z"):
            table[int(pid)] = (int(parent), started)
    return table


class Tracker:
    """Remembers every process started below one child, even after it is orphaned
    or moves to its own session (scripts/run_tests.py does that with pytest)."""

    def __init__(self, pid):
        self.root, self.seen = pid, {}

    def alive(self):
        table = process_table()
        if self.root in table:
            self.seen.setdefault(self.root, table[self.root][1])
        live = {pid for pid, started in self.seen.items() if pid in table and table[pid][1] == started}
        grew = True
        while grew:
            new = {pid for pid, (parent, _) in table.items() if parent in live} - live
            self.seen.update({pid: table[pid][1] for pid in new})
            live |= new
            grew = bool(new)
        return live

    def kill(self):
        """Terminate everything. Return the pids that survived, which should be none."""
        for sig, seconds in ((signal.SIGTERM, TERM_SECONDS), (signal.SIGKILL, TERM_SECONDS)):
            deadline = time.monotonic() + seconds
            signalled = set()
            while live := self.alive():
                # SIGKILL is repeated for late children; SIGTERM is sent once per process.
                for pid in live if sig == signal.SIGKILL else live - signalled:
                    try:
                        os.kill(pid, sig)
                    except (ProcessLookupError, PermissionError):
                        pass
                signalled |= live
                if time.monotonic() > deadline:
                    break
                time.sleep(0.1)
            else:
                return set()
        return self.alive()


class Controller:
    def __init__(self, seed, count, publish=False):
        self.seed, self.count, self.publishing = seed, count, publish
        now = datetime.datetime.now()
        self.stamp = f"{now:%m%d-%H%M%S}"
        self.run_id = f"run-{self.stamp}-seed{seed}"
        self.folder = RUNS / self.run_id
        self.case_id = None
        self.interrupted = False
        self.branch = None
        self.kill_note = "no process was running"

    # --- records -------------------------------------------------------------
    def event(self, agent, stage, status, summary, artifact=None):
        row = {"timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
               "run_id": self.run_id, "case_id": self.case_id, "agent": agent, "stage": stage, "status": status,
               "summary": " ".join(str(summary).split())[:300], "artifact_ref": artifact}
        with open(RUNS / "events.jsonl", "a") as log:
            log.write(json.dumps(row) + "\n")
        print(f"{row['timestamp'][11:19]} {self.case_id or '-':<24} {agent:<10} {stage:<8} {status:<7} {row['summary']}"
              + (f"  [{artifact}]" if artifact else ""), flush=True)

    def check_stop(self):
        if self.interrupted or STOP.exists():
            raise Stopped

    # --- processes -----------------------------------------------------------
    def supervise(self, command, seconds, log_path, on_line=None):
        """Run a child to its end. STOP and the time limit kill it and all its descendants."""
        self.check_stop()
        with open(log_path, "wb") as log, open(f"{log_path}.stderr", "wb") as errors:
            child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=errors,
                                     start_new_session=True)
        tracker = Tracker(child.pid)
        deadline = time.monotonic() + seconds
        try:
            with open(log_path, errors="replace") as stream:
                partial = ""
                while True:
                    ended = child.poll() is not None  # read once more after the end
                    tracker.alive()
                    partial += stream.read()
                    *lines, partial = partial.split("\n")
                    for line in lines:
                        if on_line:
                            on_line(line)
                    self.check_stop()
                    if ended:
                        return child.returncode
                    if time.monotonic() > deadline:
                        raise Blocked(f"time limit of {seconds} s exceeded; processes terminated")
                    time.sleep(POLL_SECONDS)
        finally:
            started = time.monotonic()
            survivors = tracker.kill()
            child.poll()
            self.kill_note = (f"{len(tracker.seen)} processes tracked, {len(survivors)} alive "
                              f"after {time.monotonic() - started:.1f} s")
            while on_line and self.calls:  # agents that were still working when the processes ended
                agent, stage = self.calls.pop(next(iter(self.calls)))
                self.event(agent, stage, "stopped", "Ended before finishing")
            if survivors:
                raise Refused(f"processes survived SIGKILL: {sorted(survivors)}")

    def full_suite(self, name):
        """Run all tests on the checked-out source. Return the names that pass."""
        import xml.etree.ElementTree as ET
        base = self.work / name
        source = ROOT / "src"
        before = tree_hash(source)
        # python3, as in the agents' runner: the dashboard starts this file with .venv's Python.
        self.supervise(["python3", "-I", "-B", "-c", FULL_SUITE, str(ROOT / "scripts"), str(source), str(base)],
                       SUITE_SECONDS, f"{base}.log")
        try:
            code = json.loads(Path(f"{base}.code").read_text())
            cases = list(ET.parse(f"{base}.xml").getroot().iter("testcase"))
        except (OSError, ValueError, ET.ParseError) as error:
            raise Blocked(f"full suite gave no report: {error}")
        passed = {f"{c.get('classname')}::{c.get('name')}" for c in cases
                  if all(c.find(tag) is None for tag in ("failure", "error", "skipped"))}
        if code not in (0, 1) or not cases or tree_hash(source) != before:
            raise Blocked(f"full suite did not finish normally (exit code {code})")
        Path(f"{base}.json").write_text(json.dumps(
            {"exit_code": code, "total": len(cases), "passed": len(passed), "failed": len(cases) - len(passed),
             "commit": git("rev-parse", "HEAD"), "source_sha256": before}, indent=2) + "\n")
        return passed, len(cases)

    def ref(self, path):
        return str(Path(path).relative_to(RUNS))

    # --- evidence ------------------------------------------------------------
    def results(self):
        """Recorded results for this candidate and case, oldest first. The only source of truth."""
        found = []
        for path in RUNS.glob("*/result.json"):
            row = json.loads(path.read_text())
            if (row.get("candidate"), row.get("case_id")) == (self.candidate, self.case_id):
                found.append(row)
        return sorted(found, key=lambda row: row["started_at"])

    def latest(self, phase):
        return next((row for row in reversed(self.results()) if row["phase"] == phase), None)

    # --- agent activity ------------------------------------------------------
    def on_stream(self, line):
        """Turn Fred's stream into events. Agent text is quoted, never used as a result."""
        try:
            message = json.loads(line)
        except ValueError:
            return
        if not isinstance(message, dict):
            return
        content = (message.get("message") or {}).get("content")
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        if message.get("type") == "assistant":
            for block in blocks:
                if block.get("type") == "tool_use" and block.get("name") == "Agent":
                    self.agent_started(block["id"], (block.get("input") or {}).get("subagent_type"))
        elif message.get("type") == "user":
            for block in blocks:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in self.calls:
                    info = message.get("tool_use_result")
                    if isinstance(info, dict) and info.get("status") == "async_launched":
                        continue  # the end arrives as a task_notification
                    text = block.get("content")
                    if isinstance(text, list):
                        text = " ".join(b.get("text", "") for b in text if isinstance(b, dict))
                    self.agent_ended(block["tool_use_id"], text or "", bool(block.get("is_error")))
        elif message.get("type") == "system" and message.get("subtype") == "task_notification":
            if message.get("tool_use_id") in self.calls:
                self.agent_ended(message["tool_use_id"], message.get("summary") or "",
                                 message.get("status") != "completed")
        elif message.get("type") == "result":
            self.last_words = str(message.get("result") or message.get("subtype"))

    def agent_started(self, call, agent):
        if agent == "shaggy":
            stage = "after" if self.latest("before") else "before"
        elif agent in STAGES:
            stage = STAGES[agent]
        else:
            return
        self.calls[call] = (agent, stage)
        self.event(agent, stage, "running", {"before": "Running the before phase", "after": "Running the after phase",
                                             "describe": "Describing the case", "diagnose": "Looking for the cause",
                                             "patch": "Patching the candidate", "review": "Reviewing the evidence"}[stage])

    def agent_ended(self, call, text, failed):
        agent, stage = self.calls.pop(call)
        if agent == "shaggy":
            new = [row for row in self.results() if row["run_id"] not in self.reported]
            for row in new:
                self.report(row)
            if not new:
                self.event(agent, stage, "blocked", "No test result was recorded")
        elif agent == "daphne":
            changes = git("diff", "--numstat", "HEAD", "--", "src", cwd=self.worktree).splitlines()
            summary = ", ".join("{2} +{0} -{1}".format(*row.split("\t")) for row in changes)
            self.event(agent, stage, "pass" if changes else "fail", summary or "No source change")
        else:
            status = "fail" if failed else "pass"
            if agent == "scooby" and not failed:
                status = "pass" if "VERDICT: PASS" in text else "fail" if "VERDICT: FAIL" in text else "blocked"
            for noise in (f"{ROOT}/", "**", "`"):  # keep local paths and Markdown off the dashboard
                text = text.replace(noise, "")
            self.event(agent, stage, status, textwrap.shorten(text, 60, placeholder="...") or "No report")

    def report(self, row):
        self.reported.add(row["run_id"])
        counts = row["counts"]
        summary = "no test report" if not counts else (
            f"{counts['total'] - counts['failed'] - counts['skipped']} of {counts['total']} tests passed"
            if row["outcome"] == "pass" else f"{counts['failed']} of {counts['total']} tests failed")
        self.event("shaggy", row["phase"], {"pass": "pass", "fail": "fail"}.get(row["outcome"], "blocked"),
                   f"{summary} (exit code {row['exit_code']})", f"{row['run_id']}/result.json")

    # --- promotion -----------------------------------------------------------
    def check_checkout(self, head=None):
        """Refuse protected branches, local changes and a branch that moved under us."""
        branch = git("branch", "--show-current")
        if not branch or branch in FORBIDDEN_BRANCHES:
            raise Refused(f"will not merge into {branch or 'a detached HEAD'}; check out a release branch")
        if self.branch and branch != self.branch:
            raise Refused(f"checked-out branch changed from {self.branch} to {branch}")
        self.branch = branch
        dirty = git("status", "--porcelain", "--untracked-files=no") or git(
            "status", "--porcelain", "--untracked-files=all", "--", "src", "tests")
        if dirty:
            raise Refused(f"commit or remove local changes first:\n{dirty}")
        if head and git("rev-parse", "HEAD") != head:
            raise Refused("the release branch moved during the case")

    def gate(self, base):
        """Return the after run, or raise. Nothing an agent wrote is considered."""
        before, after = self.latest("before"), self.latest("after")
        for row in self.results():
            if row["run_id"] not in self.reported:
                self.report(row)
        if not before or not after:
            missing = " and ".join(n for n, row in (("before", before), ("after", after)) if not row)
            words = f"; Fred: {self.last_words}" if self.last_words else ""
            raise Blocked(f"VERDICT: UNKNOWN, no {missing} run recorded{words}")
        verdict, reason = evaluate(ROOT, before["run_id"], after["run_id"])
        if verdict == "PASS" and after["verifier_commit"] != base:
            verdict, reason = "UNKNOWN", "evidence belongs to another commit"
        if verdict == "FAIL":
            raise Failed(f"VERDICT: FAIL, {reason}")
        if verdict != "PASS":
            raise Blocked(f"VERDICT: UNKNOWN, {reason}")
        return after

    def commit_candidate(self, base, after):
        """Commit exactly the source that was tested."""
        if git("rev-parse", "HEAD", cwd=self.worktree) != base:
            raise Blocked("candidate branch moved during the case")
        changed = git("status", "--porcelain", "--ignored", "--untracked-files=all", cwd=self.worktree).splitlines()
        # git() strips the output, so split on the first space after the status letters.
        outside = [line for line in changed if not line.strip().split(None, 1)[1].startswith("src/")
                   or line.startswith("!!")]
        if outside:
            raise Blocked(f"candidate has changes outside src/ or ignored files: {outside}")
        git("add", "--", "src", cwd=self.worktree)
        git("commit", "-m", f"Repair {self.case_id}\n\nEvidence: {after['run_id']}", cwd=self.worktree)
        if tree_hash(self.worktree / "src") != after["candidate_sha256"]:
            raise Blocked("candidate changed after the gate")
        return git("rev-parse", "HEAD", cwd=self.worktree)

    def promote(self, base, after):
        self.stage = "merge"
        commit = self.commit_candidate(base, after)
        self.event("controller", "merge", "running", "Full suite before the merge")
        passed_before, total = self.full_suite("full-before")
        self.check_checkout(base)
        self.check_stop()
        merge = None
        try:
            try:
                git("merge", "--no-ff", "-m", f"Merge verified repair of {self.case_id}", commit)
            except Refused as error:
                subprocess.run(["git", "merge", "--abort"], cwd=ROOT, capture_output=True)
                raise Blocked(str(error))
            merge = git("rev-parse", "HEAD")
            if git("rev-parse", "HEAD:src") != git("rev-parse", f"{commit}:src"):
                raise Blocked("merged source differs from the tested source")
            passed_after, _ = self.full_suite("full-after")
            lost = sorted(passed_before - passed_after)
            if lost:
                raise Failed(f"{len(lost)} tests that passed before now fail, first: {lost[0]}")
            if not any(f"[{self.case_id}]" in name for name in passed_after):
                raise Failed("the repaired case fails in the full suite")
            self.check_stop()
        except BaseException as error:
            if merge:
                self.revert(merge, error)
            raise
        self.record_regression()
        self.event("controller", "merge", "pass",
                   f"Merged {merge[:7]} into {self.branch}; full suite {len(passed_before)} to {len(passed_after)} "
                   f"of {total} passed, none lost", merge)
        if self.publishing:
            self.publish(after, merge, len(passed_before), len(passed_after), total)

    def remote(self, name, *command):
        """Run one GitHub command under STOP and a time limit. Return its output."""
        log = self.work / f"publish-{name}.log"
        if self.supervise(list(command), PUBLISH_SECONDS, log):
            raise Blocked(f"{name} failed: {Path(f'{log}.stderr').read_text().strip()[-200:]}")
        return log.read_text().strip()

    def publish(self, after, merge, passed_before, passed_after, total):
        """Open a pull request for the merged repair, then push the release branch."""
        self.stage = "publish"
        head = f"candidate/{self.candidate}"
        before = self.latest("before")
        body = self.work / "pull-request.md"
        body.write_text(f"""Automatic repair of synthetic scenario `{self.case_id}` in the fictional bank.

| Evidence | Before | After |
|---|---|---|
| Selected case and known passes | {before['counts']['failed']} of {before['counts']['total']} failed | {after['counts']['failed']} of {after['counts']['total']} failed |
| Full suite, passed | {passed_before} of {total} | {passed_after} of {total} |

**VERDICT: PASS**, computed by `scripts/evidence.py` from recorded results, not from agent reports.

- Test runs: `{before['run_id']}`, `{after['run_id']}`
- Tested source SHA-256: `{after['candidate_sha256']}`
- Verifier commit: `{after['verifier_commit']}`
- Merge commit: `{merge}`

The tests cover {total} checks, not every possible bug.
""")
        self.remote("push-candidate", "git", "push", "origin", f"{head}:refs/heads/{head}")
        url = self.remote("create", "gh", "pr", "create", "--base", self.branch, "--head", head,
                          "--title", f"Repair {self.case_id}", "--body-file", str(body)).splitlines()[-1]
        self.remote("push-release", "git", "push", "origin", f"{self.branch}:refs/heads/{self.branch}")
        for attempt in range(8):  # GitHub notices the merge with a short delay
            state = self.remote("state", "gh", "pr", "view", url, "--json", "state", "--jq", ".state")
            if state == "MERGED":
                self.event("controller", "publish", "pass", f"Pull request merged: {url}", merge)
                return
            time.sleep(1)
        raise Blocked(f"{url} is {state}, not merged")

    def revert(self, merge, error):
        why = "STOP" if isinstance(error, Stopped) else str(error) or type(error).__name__
        if git("rev-parse", "HEAD") != merge:
            raise Refused(f"cannot undo merge {merge[:7]}: the branch moved. Undo it by hand")
        git("revert", "--no-edit", "-m", "1", merge)
        undo = git("rev-parse", "HEAD")
        self.event("controller", "merge", "stopped" if isinstance(error, Stopped) else "fail",
                   f"Merge {merge[:7]} undone: {why}", undo)
        self.undone = True

    def record_regression(self):
        path = ROOT / REGRESSIONS
        cases = json.loads(path.read_text())
        if self.case_id not in cases:
            path.write_text(json.dumps(sorted([*cases, self.case_id]), indent=2) + "\n")
            git("commit", "-m", f"Add {self.case_id} to the regression cases", "--", REGRESSIONS)

    # --- the loop ------------------------------------------------------------
    def run_case(self):
        self.check_stop()
        self.check_checkout()
        base = git("rev-parse", "HEAD")
        self.candidate = f"{self.case_id}-{self.stamp}"
        self.worktree = ROOT / "worktrees" / self.candidate
        self.work = self.folder / self.candidate
        self.work.mkdir(parents=True)
        self.calls, self.reported, self.last_words = {}, set(), ""
        self.stage, self.undone = "gate", False
        git("worktree", "add", str(self.worktree), "-b", f"candidate/{self.candidate}", base)
        self.supervise(agent_command(self.case_id, self.candidate), AGENT_SECONDS,
                       self.work / "stream.jsonl", self.on_stream)
        before = self.latest("before")
        if before and before["outcome"] == "pass":
            for row in self.results():
                if row["run_id"] not in self.reported:
                    self.report(row)
            self.event("controller", "before", "pass", "Nothing to repair", f"{before['run_id']}/result.json")
            return
        after = self.gate(base)
        self.event("controller", "gate", "pass", "VERDICT: PASS, failure reproduced, then the tests passed",
                   f"{after['run_id']}/candidate.diff")
        self.promote(base, after)

    def run(self):
        """Run the selected cases and return the exit code."""
        worst = 0
        try:
            for case_id in select(self.seed, self.count)["case_ids"]:
                self.case_id, self.kill_note = case_id, "no process was running"
                self.check_stop()
                self.event("controller", "select", "pass", f"Seed {self.seed} selected {case_id}")
                try:
                    self.run_case()
                except Failed as error:
                    worst = max(worst, 1)
                    if not self.undone:  # the undo already has its own event
                        self.event("controller", self.stage, "fail", f"Not merged. {error}")
                except Blocked as error:
                    worst = max(worst, 2)
                    if not self.undone:
                        lead = "Merged, but not published." if self.stage == "publish" else "Not merged."
                        self.event("controller", self.stage, "blocked", f"{lead} {error}")
            return worst
        except Stopped:
            self.event("controller", "stop", "stopped", f"STOP: {self.kill_note}. Nothing merged after STOP")
            if STOP.exists():  # handled; keep it with the run so the next start is not blocked
                STOP.rename(self.folder / "STOP")
            return 4
        except Refused as error:
            self.event("controller", "stop", "blocked", error)
            return 3


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--count", type=int, default=1, choices=range(1, MAX_CASES + 1))
    parser.add_argument("--publish", action="store_true", help="open a GitHub pull request for each merged repair")
    args = parser.parse_args(argv)
    RUNS.mkdir(exist_ok=True)
    with open(RUNS / "controller.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("REFUSED: another controller is running")
            return 3
        if STOP.exists():
            print("REFUSED: runs/STOP exists. Remove it to allow a new run: rm runs/STOP")
            return 3
        controller = Controller(args.seed, args.count, args.publish)
        try:
            controller.check_checkout()
            if args.publish:
                pushed = git("ls-remote", "origin", f"refs/heads/{controller.branch}").split()
                if not pushed or pushed[0] != git("rev-parse", "HEAD"):
                    raise Refused(f"push the branch first: git push -u origin {controller.branch}")
        except Refused as error:
            print(f"REFUSED: {error}")
            return 3
        controller.folder.mkdir()

        def interrupt(*_):
            controller.interrupted = True
        for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(name, interrupt)
        return controller.run()


if __name__ == "__main__":
    raise SystemExit(main())
