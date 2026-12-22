"""Controller-owned, deterministic scenario selection. No agent chooses a case.

Ranks case IDs by SHA-256(seed:id), so a seed gives the same order on every
Python version for the same catalog.
"""
import argparse
import hashlib
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "scenarios" / "catalog.json"
MAX_CASES = 3  # CLAUDE.md: max 3 cases per run


def select(seed, count, catalog=CATALOG):
    raw = catalog.read_bytes()
    ids = [row["id"] for row in json.loads(raw)]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate case IDs in catalog")
    ranked = sorted(ids, key=lambda i: hashlib.sha256(f"{seed}:{i}".encode()).hexdigest())
    return {
        "seed": seed,
        "case_ids": ranked[:count],
        "catalog_sha256": hashlib.sha256(raw).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--count", type=int, default=1, choices=range(1, MAX_CASES + 1))
    args = parser.parse_args()
    print(json.dumps(select(args.seed, args.count), indent=2))
