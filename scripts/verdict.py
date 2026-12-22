"""Print the deterministic verdict for a before/after pair. Exit 0 only for PASS."""
import argparse
from pathlib import Path

from evidence import evaluate

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--before", required=True)
parser.add_argument("--after", required=True)
args = parser.parse_args()
verdict, reason = evaluate(Path(__file__).resolve().parents[1], args.before, args.after)
print(f"VERDICT: {verdict}\nREASON: {reason}")
raise SystemExit({"PASS": 0, "FAIL": 1}.get(verdict, 2))
