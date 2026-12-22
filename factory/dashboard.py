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

# Original miniature robot portraits. All paths share a 48 × 48 grid.
PORTRAITS = {
    "fred": ("#5adfff", "M8 20Q8 12 16 12H32Q40 12 40 20V32Q40 40 32 40H16Q8 40 8 32Z M22 12V6H26V12 M4 22H8V31H4Z M40 22H44V31H40Z",
             "M13 18H35V30H13Z M19 34H29"),
    "phantom": ("#bd9aff", "M7 41V23C7 0 41 0 41 23V41L32 36L24 42L16 36Z",
                "M13 20Q24 15 35 20V30Q24 34 13 30Z"),
    "shaggy": ("#a1eb65", "M9 21L7 11L16 14L23 4L27 13L39 8L38 20Q46 39 24 41Q3 40 9 21Z",
               "M12 25A7 7 0 1 0 26 25A7 7 0 1 0 12 25M25 25A6 6 0 1 0 37 25A6 6 0 1 0 25 25M21 35H27"),
    "velma": ("#ffb45d", "M6 25A18 18 0 0 1 42 25L44 34L34 36L30 41H18L14 36L4 34Z",
              "M10 19H38V29L33 33H15L10 29Z M21 37H27"),
    "daphne": ("#ff87c4", "M8 18L17 9H31L40 18V33L29 41H19L8 33Z M9 20L3 12V29L9 32 M39 20L45 12V29L39 32",
               "M12 18L24 21L36 18V29L24 34L12 29Z"),
    "scooby": ("#ffda73", "M7 20L13 10H35L41 20L38 35L24 43L10 35Z M12 13L7 4L5 17 M36 13L41 4L43 17",
               "M11 19H37L34 31H14Z M20 35H28L24 38Z"),
    "controller": ("#64ebce", "M24 3L43 11V24Q42 36 24 45Q6 36 5 24V11Z",
                   "M24 9L37 15V24Q36 32 24 38Q12 32 11 24V15Z"),
}


def portrait(agent):
    tint, shell, mask = PORTRAITS[agent]
    lights = ('<path d="M17 23L22 28L31 18" fill="none" stroke="currentColor" stroke-width="3"/>'
              if agent == "controller" else
              '<path d="M19 24V27M30 24V27" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" color="{tint}">'
            f'<path d="{shell}" fill="currentColor" stroke="currentColor" stroke-linejoin="round"/>'
            f'<path d="{mask}" fill="#081321" stroke="#081321" stroke-width="2" stroke-linejoin="round"/>'
            f'{lights}</svg>')
    encoded = base64.b64encode(svg.encode()).decode()
    return f'<img alt="" src="data:image/svg+xml;base64,{encoded}">'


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


def member(agent, role, events):
    status = next((e["status"] for e in reversed(events) if e["agent"] == agent), None)
    active = status == "running" and events[-1]["agent"] == agent
    return (f'<div class="member{" active" if active else ""}">{portrait(agent)}'
            f'<b>{agent.title()}</b><span class="badge {color(status)}">{show(status)}</span>'
            f'<small>({role})</small></div>')


def crew(events):
    return "".join(member(agent, role, events) for agent, role in CREW.items())


def timeline(events):
    rows = []
    for event in events[-8:]:
        try:
            elapsed = datetime.fromisoformat(event["timestamp"]) - datetime.fromisoformat(events[0]["timestamp"])
            minutes, seconds = divmod(int(elapsed.total_seconds()), 60)
            stamp = f"{minutes:02}:{seconds:02}"
        except (TypeError, ValueError):
            stamp = DASH
        name = event["stage"] if event["agent"] == "controller" else event["agent"]
        tone = "ghost" if name == "phantom" else ""
        rows.append(f'<li><span class="mono">{stamp}</span><span class="{tone}">{show(name.title())}</span>'
                    f'<span class="{color(event["status"])}" title="{show(event.get("summary"))}">'
                    f'{show(event.get("summary"))}</span></li>')
    return "".join(rows) or "<li>–</li>"


def proof(title, report):
    passed, failed, _ = counts(report)
    outcome = report.get("outcome", DASH)
    return (f'<div>{title}<strong class="{color(outcome)}">{show(outcome).upper()}</strong>'
            f'<span class="dim">{show(passed)} passed, {show(failed)} failed<br>'
            f'exit code {show(report.get("exit_code"))}</span></div>')


def diff(after):
    if not after:
        return DASH
    path = RUNS / after["run_id"] / "candidate.diff"
    lines = []
    changes = []
    if not path.is_symlink():
        for line in read(path).splitlines():
            tone = "dim" if line.startswith(("---", "+++", "@@", "diff ", "index ")) else {
                "+": "ok", "-": "bad"}.get(line[:1], "")
            lines.append(f'<span class="{tone}">{escape(line)}</span>')
            if tone in ("ok", "bad") or line.startswith("+++ "):
                changes.append(lines[-1])
    full = "\n".join(lines) or DASH
    if not changes:
        return f'<pre>{full}</pre>'
    return ('<details><summary>Full diff</summary><pre>' + full
            + '</pre></details><pre class="changes">' + "\n".join(changes) + '</pre>')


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


def controls(case, status, finished, sample, events):
    lock, jobs = worker()
    with lock:
        active = "child" in jobs and jobs["child"].poll() is None
    if sample:
        st.html('<div class="sample">SAMPLE DATA</div>')
    header, seed_box, count_box, start, stop = st.columns([8, 1.7, 1.6, 1, 1], vertical_alignment="center")
    recorded = "RECORDED RUN" if finished and not active else ""
    header.html(f'''<div class="brand">{portrait("phantom")}<b>SCOOBY<span class="ok">.</span>DEBUG</b>
        <span class="dim">CASE {show(case)} &nbsp; v0.1</span>
        <span class="record">{recorded}</span><strong class="{color(status)}">{status}</strong></div>''')
    local = RUNS == ROOT / "runs" and not sample
    selection = next((e.get("summary") for e in events if e["stage"] == "select"), "")
    recorded_seed = re.match(r"Seed (\d+) selected ", str(selection))
    default_seed = int(recorded_seed[1]) if recorded_seed and not local else 0
    seed = seed_box.number_input("Seed", min_value=0, value=default_seed, label_visibility="collapsed",
                                 key="seed", disabled=not local)
    count = count_box.number_input("Count", min_value=1, max_value=3, value=1,
                                   key="count", label_visibility="collapsed", disabled=not local)
    blocked = not local or not CONTROLLER.is_file() or active or (RUNS / "STOP").exists()
    hint = "Launch the local controller with the selected seed"
    if not local:
        hint = "Read-only data folder"
    elif not CONTROLLER.is_file():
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
                   disabled=not local or not (active or (case and not finished))):
        RUNS.mkdir(exist_ok=True)
        (RUNS / "STOP").touch()
        st.rerun()
    if local and (RUNS / "STOP").exists():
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
    controls(case, status, finished, sample, events)

    progress, merged = suite_progress(events, cases)
    stats = [
        (progress, "Full suite · tests passed"),
        (merged if events else DASH, "Repairs merged"),
        (minutes_elapsed(events), "Minutes elapsed"),
    ]
    strip = "".join(f'<div class="panel"><span>{label}</span><b>{n}</b></div>' for n, label in stats)
    release = [
        ("Candidate", (after or before).get("candidate")),
        ("Commit", commit),
        ("Merged", "MERGED" if commit else None),
        ("Deployed", "DEPLOYED" if deployed else None),
    ]
    evidence = "".join(f'<dt>{label}</dt><dd class="mono">{show(data)}</dd>' for label, data in release)
    st.html(f'''<div class="board">
      <section class="stats" aria-label="Totals">{strip}</section>
      <section class="mid">
        <div class="panel"><h2>Scooby Squad</h2><div class="crew">{crew(events)}</div></div>
        <div class="panel"><h2>Incident timeline</h2><ol class="time">{timeline(events)}</ol></div>
        <div class="panel checks">
          {member("controller", "script: makes the final decision", events)}
          <h2>Independent checks</h2>
          <div class="proof">{proof("Before", before)}{proof("After", after)}</div>
          <div class="verdict {color(value)}"><strong>VERDICT: {show(value)}</strong>
          <div>{show(reason)}</div></div>
        </div>
      </section>
      <section class="bottom">
        <div class="panel patch"><h2>Git diff</h2>{diff(after)}</div>
        <div class="panel"><h2>Release evidence</h2><dl>{evidence}</dl></div>
      </section>
    </div>''')


st.set_page_config(page_title="Scooby.Debug", layout="wide")
st.html(ROOT / "factory/dashboard_assets/dashboard.css")
dashboard()
