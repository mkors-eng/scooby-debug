"""Select which acceptance cases run. See CONTRACT.md."""
import json
import os
from pathlib import Path

import pytest

REGRESSIONS = Path(__file__).with_name("regression_cases.json")


def pytest_configure(config):
    config.addinivalue_line("markers", "smoke: baseline behaviour that must always pass")
    config.addinivalue_line("markers", "acceptance: one catalog scenario from ACCEPTANCE.md")


def pytest_collection_modifyitems(config, items):
    selected = os.environ.get("SCOOBY_CASE_ID")
    if not selected:
        return
    wanted = {selected, *json.loads(REGRESSIONS.read_text())}
    cases = {item: item.callspec.id for item in items if item.get_closest_marker("acceptance")}
    missing = wanted - set(cases.values())
    if missing:
        raise pytest.UsageError(f"cases not found in the suite: {sorted(missing)}")
    dropped = [item for item, case_id in cases.items() if case_id not in wanted]
    config.hook.pytest_deselected(items=dropped)
    items[:] = [item for item in items if item not in dropped]
