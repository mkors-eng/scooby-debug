"""Deterministic gate for an Islo Line. Exit 0 PASS, 1 FAIL, 2 UNKNOWN.

Run the copy from the base branch, so a repair cannot change its own judge:

    git show origin/BASE:factory/islo_gate.py | python3 - --base origin/BASE --case CASE_ID

Compares two commits: BASE and HEAD. The tests always come from BASE and only
src/ comes from HEAD. PASS needs all of: only src/ changed, the case fails on
BASE, it passes on HEAD, and every test that passed on BASE still passes.
Add --before to check only that the case fails on BASE (exit 0 if it does).

This is not scripts/run_tests.py: that one needs the macOS sandbox. Here the
disposable Islo machine is the isolation, and the network is not blocked.
"""
import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

LAUNCH = "import sys, pytest; sys.path.append(sys.argv[1]); sys.exit(pytest.main(sys.argv[2:]))"


def git(*args, text=True):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=text).stdout


def finish(verdict, reason, **numbers):
    print(json.dumps({"verdict": verdict, "reason": reason, **numbers}, indent=2))
    print(f"VERDICT: {verdict}\nREASON: {reason}")
    raise SystemExit({"PASS": 0, "FAIL": 1}.get(verdict, 2))


def unpack(commit, path, target):
    with tarfile.open(fileobj=io.BytesIO(git("archive", commit, path, text=False))) as archive:
        if any(not (member.isfile() or member.isdir()) for member in archive):
            finish("UNKNOWN", f"{path} contains a link")
        # Links were refused above. Early Python 3.11 releases have no extraction filters.
        archive.extractall(target, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))


def suite(trusted, source, name):
    """Run every test against one source tree. Return (names that pass, total)."""
    report = trusted / f"{name}.xml"
    env = {"PATH": os.environ["PATH"], "HOME": str(trusted), "LANG": "C.UTF-8", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
           "SCOOBY_CATALOG": str(trusted / "scenarios/catalog.json")}
    try:
        done = subprocess.run([sys.executable, "-I", "-B", "-c", LAUNCH, str(source), str(trusted / "tests"), "-q",
                               "-p", "no:cacheprovider", "--import-mode=importlib", f"--rootdir={trusted / 'tests'}",
                               f"--junitxml={report}"], cwd=trusted, env=env, capture_output=True, text=True, timeout=60)
        cases = list(ET.parse(report).getroot().iter("testcase"))
    except (subprocess.TimeoutExpired, OSError, ET.ParseError) as error:
        finish("UNKNOWN", f"{name}: no test report ({type(error).__name__})")
    if done.returncode not in (0, 1) or not cases:
        finish("UNKNOWN", f"{name}: tests did not finish normally: {done.stdout[-500:]}")
    passed = {c.get("name") for c in cases if all(c.find(t) is None for t in ("failure", "error", "skipped"))}
    return passed, len(cases)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--before", action="store_true")
    args = parser.parse_args()
    base, head = git("rev-parse", f"{args.base}^{{commit}}").strip(), git("rev-parse", "HEAD").strip()
    with tempfile.TemporaryDirectory(prefix="scooby-gate-") as folder:
        trusted = Path(folder).resolve()
        for path in ("tests", "scenarios"):
            unpack(base, path, trusted)
        if args.case not in {row["id"] for row in json.loads((trusted / "scenarios/catalog.json").read_text())}:
            finish("UNKNOWN", "case is not in the catalog")
        unpack(base, "src", trusted / "old")
        passed_before, total = suite(trusted, trusted / "old/src", "before")
        ran = f"[{args.case}]"
        numbers = {"case": args.case, "base": base, "head": head, "total": total, "passed_before": len(passed_before)}
        if any(ran in name for name in passed_before):
            finish("UNKNOWN", "nothing to repair: the case already passes on the base", **numbers)
        if args.before:
            print(json.dumps(numbers, indent=2))
            print("REPRODUCED: the case fails on the base")
            return
        if git("status", "--porcelain").strip():
            finish("UNKNOWN", "commit all changes first", **numbers)
        if subprocess.run(["git", "merge-base", "--is-ancestor", base, head]).returncode:
            finish("UNKNOWN", "HEAD does not contain the latest base", **numbers)
        changed = git("diff", "--name-only", "--no-renames", base, head).splitlines()
        if not changed:
            finish("UNKNOWN", "nothing changed", **numbers)
        outside = [name for name in changed if not name.startswith("src/")]
        if outside:
            finish("FAIL", f"changed files outside src/: {outside}", **numbers)
        unpack(head, "src", trusted / "new")
        passed_after, total_after = suite(trusted, trusted / "new/src", "after")
        numbers["passed_after"] = len(passed_after)
        lost = sorted(passed_before - passed_after)
        if total_after != total:
            finish("UNKNOWN", "the number of tests changed", **numbers)
        if lost:
            finish("FAIL", f"{len(lost)} tests that passed before now fail, first: {lost[0]}", **numbers)
        if not any(ran in name for name in passed_after):
            finish("FAIL", "the selected case still fails", **numbers)
        finish("PASS", "the failure was reproduced, then repaired, and no passing test was lost", **numbers)


main()
