"""Shared evidence rules: hashing and the PASS / FAIL / UNKNOWN decision."""
import hashlib
import json
import re
from pathlib import Path

NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
RUN_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,119}")
# The verifier. Must be committed and unmodified for a run to count.
PROTECTED = ("tests", "scenarios", "scripts", ".claude", "ACCEPTANCE.md", "CLAUDE.md")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tree_hash(root):
    """Hash every file under root. Symlinks are refused: they can point outside it."""
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"symlink not allowed in candidate: {path}")
        if path.is_file():
            digest.update(f"{path.relative_to(root)}\0{sha(path.read_bytes())}\n".encode())
    return digest.hexdigest()


def load_run(root, run_id):
    if not RUN_ID.fullmatch(run_id):
        raise ValueError("invalid run id")
    folder = root / "runs" / run_id
    result = json.loads((folder / "result.json").read_text())
    for name, key in (("output.txt", "output_sha256"), ("candidate.diff", "diff_sha256")):
        if sha((folder / name).read_bytes()) != result[key]:
            raise ValueError(f"{name} does not match its recorded hash")
    return result


def evaluate(root, before_id, after_id):
    """Return (verdict, reason). Anything missing, stale or inconsistent is UNKNOWN."""
    root = Path(root)
    try:
        before, after = load_run(root, before_id), load_run(root, after_id)
        if (before["phase"], after["phase"]) != ("before", "after"):
            return "UNKNOWN", "need one before run and one after run"
        for key in ("case_id", "candidate", "verifier_commit"):
            if before[key] != after[key]:
                return "UNKNOWN", f"before and after runs differ in {key}"
        source = root / "worktrees" / after["candidate"] / "src"
        if tree_hash(source) != after["candidate_sha256"]:
            return "UNKNOWN", "candidate changed since the after run"
        if after["outcome"] == "fail":
            return "FAIL", "after run failed"
        if after["outcome"] != "pass":
            return "UNKNOWN", f"after run outcome is {after['outcome']}"
        if before["outcome"] != "fail":
            return "UNKNOWN", "before run did not reproduce a failure"
        if before["candidate_sha256"] == after["candidate_sha256"]:
            return "UNKNOWN", "candidate did not change between runs"
        return "PASS", "failure reproduced, then the full suite passed"
    except (OSError, ValueError, KeyError, TypeError) as error:
        return "UNKNOWN", f"evidence missing or invalid: {error}"
