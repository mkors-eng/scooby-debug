"""Local, event-driven Scooby.Debug console."""

import base64
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from html import escape
from pathlib import Path
from threading import Lock

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "factory/controller.py"
RUNS = Path(os.environ.get("SCOOBY_RUNS", ROOT / "runs")).resolve()
DASH = "–"
CREW = {
    "fred": "team lead: plans and delegates",
    "phantom": "case presenter: describes the fault",
    "shaggy": "tester: reproduces it and runs the checks",
    "velma": "investigator: finds the root cause",
    "daphne": "developer: fixes the code",
    "scooby": "evidence reviewer: may object, cannot approve",
}

ASSETS = ROOT / "factory/dashboard_assets"


def artwork(name):
    encoded = base64.b64encode((ASSETS / f"{name}.svg").read_bytes()).decode()
    alt = "Scooby-Doo" if name == "logo" else ""
    return f'<img alt="{alt}" src="data:image/svg+xml;base64,{encoded}">'


def show(value):
    return escape(str(value)) if value is not None and value != "" else DASH


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def record(line):
    try:
        data = json.loads(line)
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}  # The writer may still be appending the last line.


def current_run():
    events = []
    for line in read(RUNS / "events.jsonl").splitlines():
        event = record(line)
        if all(isinstance(event.get(k), str) for k in
               ("run_id", "case_id", "agent", "stage", "status", "timestamp")):
            events.append(event)
    return [e for e in events if e["run_id"] == events[-1]["run_id"]]


def result(event):
    ref = event.get("artifact_ref")
    if not isinstance(ref, str) or not re.fullmatch(r"[a-z0-9_-]+/result\.json", ref):
        return {}
    path = RUNS / ref
    if path.resolve() != path:
        return {}
    data = record(read(path))
    if (data.get("run_id") == path.parent.name and data.get("phase") == event["stage"]
            and data.get("case_id") == event["case_id"]):
        return data
    return {}


def verdict(before, after, gate, sample):
    if not before or not after:
        return DASH, "Waiting for both test reports."
    if sample:
        # Fixtures have no hash manifests, output logs or candidate worktree.
        summary = gate.get("summary")
        for value in ("PASS", "FAIL", "UNKNOWN"):
            if summary == f"VERDICT: {value}" and (value != "PASS" or gate["status"] == "pass"):
                return value, "Recorded sample gate. Hash evidence is unavailable."
        return DASH, "Waiting for the recorded sample gate."
    if RUNS.name != "runs":
        return "UNKNOWN", "The verifier requires a runs directory."
    # Load only this checkout's verifier, even for a read-only sibling run.
    check = subprocess.run(
        [sys.executable, "-B", "-c",
         "import json, sys; from scripts.evidence import evaluate; "
         "print(json.dumps(evaluate(*sys.argv[1:])))",
         str(RUNS.parent), before["run_id"], after["run_id"]],
        cwd=ROOT, capture_output=True, text=True,
    )
    if check.returncode:
        return "UNKNOWN", "The evidence check could not finish."
    return json.loads(check.stdout)


def merge_commit(event):
    ref = event.get("artifact_ref")
    if event.get("status") != "pass" or not re.fullmatch(r"[0-9a-f]{7,40}", str(ref)):
        return None
    git = subprocess.run(["git", "show", "-s", "--format=%H %P", ref, "--"],
                         cwd=ROOT, capture_output=True, text=True)
    fields = git.stdout.split()
    if git.returncode == 0 and len(fields) >= 3 and fields[0].startswith(ref):
        return fields[0][:12]


def counts(report):
    data = report.get("counts")
    if not isinstance(data, dict):
        return None, None, None
    total, failed, skipped = (data.get(k) for k in ("total", "failed", "skipped"))
    if all(type(n) is int for n in (total, failed, skipped)):
        return total - failed - skipped, failed, total
    return None, failed, total


def inspect_case(events, sample):
    stages = {}
    for event in events:
        stage = event["stage"]
        if stage in ("before", "patch", "after"):
            for key in ("gate", "merge", "deploy"):
                stages.pop(key, None)
            stages.pop("after", None)
        stages[stage] = event
    before = result(stages.get("before", {}))
    after = result(stages.get("after", {}))
    value, reason = verdict(before, after, stages.get("gate", {}), sample)
    return before, after, value, reason, stages


def state(last, value, commit, deployed):
    stage, status = last.get("stage"), last.get("status")
    if not last:
        return "IDLE", False
    if status == "stopped" or stage == "stop" and status == "pass":
        return "STOPPED", True
    if status == "blocked" or (status == "fail" and stage != "before") or value == "FAIL":
        return "FAILED", True
    if stage == "before" and status == "pass":
        return "CHECKED", True
    if value == "PASS":
        if deployed:
            return "DEPLOYED", True
        if commit:
            return "MERGED", True
        return "VERIFIED", stage in ("gate", "merge", "deploy") and status == "pass"
    if stage in ("gate", "merge", "deploy") and status == "pass":
        return "UNKNOWN", True
    if stage == "patch":
        return "PATCHING", False
    if stage in ("after", "review", "gate"):
        return "VERIFYING", False
    return "INVESTIGATING", False


def color(status):
    if status in ("pass", "PASS", "VERIFIED", "MERGED", "DEPLOYED", "CHECKED"):
        return "ok"
    if status in ("fail", "blocked", "FAIL", "FAILED", "STOPPED", "UNKNOWN"):
        return "bad"
    return "dim" if status in (None, DASH, "IDLE", "pending") else "ghost"


QUESTIONS = {
    "repeat_operation": "Can the same payment go through twice?",
    "deposit": "Does the deposit reach the right account?",
    "withdrawal": "Does a withdrawal deduct the right amount?",
    "transfer": "Does the transfer move the right amount?",
    "invalid_amount": "Does the bank reject invalid amounts?",
    "insufficient_funds": "Can you spend more than you have?",
    "unknown_account": "What happens if an account is missing?",
    "history_consistency": "Does the transaction history match the balance?",
}

ACTIONS = {
    "select": "Selecting a case", "describe": "Explaining the problem",
    "before": "Reproducing the problem", "diagnose": "Finding the cause",
    "patch": "Fixing the code", "after": "Testing the fix",
    "review": "Reviewing the evidence", "gate": "Checking the evidence",
    "merge": "Checking the full test suite", "publish": "Publishing the repair",
}


def story(case, last, value, after):
    category = re.sub(r"-[0-9]+$", "", case or "")
    question = QUESTIONS.get(category, (case or "Ready to investigate").replace("_", " ").capitalize())
    if last.get("status") == "running":
        return question, ACTIONS.get(last["stage"], last.get("summary"))
    if last.get("status") in ("blocked", "stopped", "fail") and last.get("stage") != "before":
        return question, last.get("summary")
    if value == "PASS":
        if category == "repeat_operation":
            return question, "The team fixed a bug that could process the same payment twice."
        return question, "The team reproduced the problem and the fix passed the checks."
    if after.get("outcome") == "fail":
        return question, "The fix still fails the checks."
    return question, ACTIONS.get(last.get("stage"), "")


def crew(last):
    members = []
    for agent, role in CREW.items():
        active = last.get("agent") == agent and last.get("status") == "running"
        label = role.split(":")[0].capitalize()
        members.append(f'<div class="person{" active" if active else ""}" title="{show(role)}">'
                       f'{artwork(agent)}<b>{agent.title()}</b><small>{label}</small></div>')
    return "".join(members)


def proof(title, report):
    passed, failed, total = counts(report)
    outcome = report.get("outcome")
    line = DASH
    if outcome == "pass" and total and passed == total:
        line = "All checks passed"
    elif failed:
        line = "1 check failed" if failed == 1 else f"{failed} checks failed"
    elif outcome:
        line = show(outcome.capitalize())
    return f'<div><span>{title}</span><b class="{color(outcome)}">{line}</b></div>'


def suite_score(folder, phase):
    path = folder / f"full-{phase}.json"
    if path.resolve() != path:
        return None
    data = record(read(path))
    passed, total = data.get("passed"), data.get("total")
    if type(passed) is int and type(total) is int and 0 <= passed <= total:
        return passed, total
    return None


def suite_progress(events, cases):
    """Follow successful merges in log order, once per case."""
    merged = {}
    for event in events:
        if event["stage"] == "merge" and event["status"] == "pass":
            merged[event["case_id"]] = event
    scores = []
    for case_id, event in merged.items():
        before, after = cases[case_id][:2]
        candidate = (after or before).get("candidate")
        run_id = event["run_id"]
        pair = [None, None]
        if re.fullmatch(r"[\w-]+", run_id):
            run = RUNS / run_id
            # The controller names candidate folders <case_id>-<stamp>.
            if not candidate and re.fullmatch(r"[\w-]+", case_id) and run.is_dir() and run.resolve() == run:
                matches = list(run.glob(f"{case_id}-*/full-before.json"))
                if len(matches) == 1:
                    candidate = matches[0].parent.name
            if isinstance(candidate, str) and re.fullmatch(r"[\w-]+", candidate):
                pair = [suite_score(run / candidate, phase) for phase in ("before", "after")]
        if not scores:
            scores.append(pair[0])
        scores.append(pair[1])
    totals = {s[1] for s in scores if s}
    if not totals:
        return DASH, len(merged)
    if len(totals) == 1:
        steps = " → ".join(str(s[0]) if s else DASH for s in scores)
        return f"{steps} of {totals.pop()}", len(merged)
    return " → ".join(f"{s[0]}/{s[1]}" if s else DASH for s in scores), len(merged)


def minutes_elapsed(events):
    if not events:
        return DASH
    try:
        start = datetime.fromisoformat(events[0]["timestamp"])
        end = datetime.fromisoformat(events[-1]["timestamp"])
        if end >= start:
            return f"{(end - start).total_seconds() / 60:.1f}"
    except (ValueError, TypeError):
        pass
    return DASH


@st.cache_resource
def worker():
    return Lock(), {}


def controls(status, finished, sample):
    lock, jobs = worker()
    with lock:
        active = "child" in jobs and jobs["child"].poll() is None
    if sample:
        st.html('<div class="sample">SAMPLE DATA</div>')
    local = RUNS == ROOT / "runs" and not sample
    header = st
    if local:
        header, seed_box, count_box, start, stop = st.columns([8, 1.7, 1.6, 1, 1], vertical_alignment="center")
    recorded = "Recorded run" if finished and not active else ""
    header.html(f'''<div class="brand">{artwork("logo")}<b>DEBUG</b>

        <span class="record">{recorded.upper()}</span><strong class="{color(status)}">{status}</strong></div>''')
    if not local:
        return
    seed = seed_box.number_input("Seed", min_value=0, value=0, key="seed", label_visibility="collapsed")
    count = count_box.number_input("Count", min_value=1, max_value=3, value=1,
                                   key="count", label_visibility="collapsed")
    blocked = not CONTROLLER.is_file() or active or (RUNS / "STOP").exists()
    hint = "Launch the local controller with the selected seed"
    if not CONTROLLER.is_file():
        hint = "Local controller is unavailable"
    elif (RUNS / "STOP").exists():
        hint = "A stop request is pending"
    if start.button("START", key="start", disabled=blocked, width="stretch",
                    help=hint):
        with lock:
            if "child" not in jobs or jobs["child"].poll() is not None:
                jobs["child"] = subprocess.Popen(
                    [sys.executable, str(CONTROLLER), "--seed", str(seed), "--count", str(count)],
                    cwd=ROOT, stdin=subprocess.DEVNULL, start_new_session=True)
        st.rerun()
    if stop.button("STOP", key="stop", width="stretch",
                   disabled=not (active or (status != "IDLE" and not finished))):
        RUNS.mkdir(exist_ok=True)
        (RUNS / "STOP").touch()
        st.rerun()
    if (RUNS / "STOP").exists():
        st.caption("STOP requested")


@st.fragment(run_every=2)
def dashboard():
    sample = (RUNS / "SAMPLE").is_file()
    events = current_run()
    last = events[-1] if events else {}
    case = last.get("case_id")
    groups = {}
    for event in events:
        groups.setdefault(event["case_id"], []).append(event)
    cases = {key: inspect_case(group, sample) for key, group in groups.items()}
    before, after, value, reason, stages = cases[case] if cases else inspect_case([], sample)
    commit = merge_commit(stages.get("merge", {}))
    deployed = stages.get("deploy", {}).get("status") == "pass"
    status, finished = state(last, value, commit, deployed)
    controls(status, finished, sample)

    progress, merged = suite_progress(events, cases)
    stats = [
        (progress, "Bank tests passed"),
        (merged if events else DASH, "Repairs merged"),
        (minutes_elapsed(events), "Minutes elapsed"),
    ]
    density = "long" if len(progress) > 21 else "medium" if len(progress) > 17 else ""
    strip = "".join(
        f'<div class="panel"><span>{label}</span><b>{n}</b>'
        f'{artwork("machine") if i == 0 else ""}</div>'
        for i, (n, label) in enumerate(stats)
    )
    question, explanation = story(case, last, value, after)
    verdict_label = {"PASS": "Fix verified", "FAIL": "Fix rejected", "UNKNOWN": "Unconfirmed"}.get(value, DASH)
    st.html(f'''<div class="board">
      <section class="story"><h1>{show(question)}</h1><div>{show(explanation) if explanation else ""}</div></section>
      <section class="stats {density}" aria-label="Totals">{strip}</section>
      <section class="comparison">
        {proof("Before the fix", before)}
        {proof("After the fix", after)}
        <div title="{show(reason)}"><span>Controller · independent check</span>
        <b class="{color(value)}">{verdict_label}</b></div>
      </section>
      <section class="squad"><h2>Scooby Squad · AI debugging team</h2><div class="crew">{crew(last)}</div></section>
    </div>''')


st.set_page_config(page_title="Scooby.Debug", layout="wide")
st.html(ASSETS / "dashboard.css")
dashboard()
