"""Acceptance tests: every catalog scenario against ACCEPTANCE.md.

Expected values are calculated here from the scenario inputs. Nothing is
derived from the bank implementation. See CONTRACT.md for the sequences.
"""
import json
import os
from collections import Counter
from pathlib import Path

import pytest

from phantom_bank import Bank

CATALOG = Path(os.environ.get("SCOOBY_CATALOG") or Path(__file__).parents[1] / "scenarios" / "catalog.json")
CASES = json.loads(CATALOG.read_text())
CATEGORIES = ("deposit", "withdrawal", "transfer", "insufficient_funds", "invalid_amount",
              "unknown_account", "repeat_operation", "history_consistency")


def operation(kind, case, operation_id=None):
    """Return (record, call) for one operation built from the scenario inputs."""
    source = None if kind == "deposit" else case["source"]
    destination = None if kind == "withdrawal" else case["destination"]
    record = {"operation_id": operation_id or case["operation_id"], "kind": kind, "source": source,
              "destination": destination, "amount_cents": case["amount_cents"]}

    def call(bank):
        if kind == "deposit":
            bank.deposit(record["operation_id"], destination, record["amount_cents"])
        elif kind == "withdrawal":
            bank.withdraw(record["operation_id"], source, record["amount_cents"])
        else:
            bank.transfer(record["operation_id"], source, destination, record["amount_cents"])
    return record, call


def replay(initial, records):
    """Independently calculate the balances that a list of records must produce."""
    balances = dict(initial)
    for record in records:
        if record["source"] is not None:
            balances[record["source"]] -= record["amount_cents"]
        if record["destination"] is not None:
            balances[record["destination"]] += record["amount_cents"]
    return balances


def assert_state(bank, initial, records, label):
    expected = replay(initial, records)
    assert bank.balances() == expected, f"{label}: wrong balances"
    assert bank.history() == records, f"{label}: wrong history"


def check_success(case, kind):
    initial, amount = case["initial_cents"], case["amount_cents"]
    bank = Bank(initial)
    record, call = operation(kind, case)
    call(bank)
    assert_state(bank, initial, [record], kind)
    change = {"deposit": amount, "withdrawal": -amount, "transfer": 0}[kind]
    assert sum(bank.balances().values()) == sum(initial.values()) + change, f"{kind}: wrong total"


def check_rejected(case, kinds):
    for kind in kinds:
        bank = Bank(case["initial_cents"])
        error = None
        try:
            operation(kind, case)[1](bank)
        except Exception as caught:  # state is checked first: it matters more than the error type
            error = caught
        assert_state(bank, case["initial_cents"], [], f"rejected {kind}")
        assert isinstance(error, ValueError), f"{kind} must be rejected with ValueError, got {error!r}"


def check_repeat(case):
    for kind in ("deposit", "withdrawal", "transfer"):
        bank = Bank(case["initial_cents"])
        record, call = operation(kind, case)
        call(bank)
        assert_state(bank, case["initial_cents"], [record], f"first {kind}")
        try:
            call(bank)
        except ValueError:
            pass
        assert_state(bank, case["initial_cents"], [record], f"repeated {kind}")


def check_history(case):
    bank = Bank(case["initial_cents"])
    records = []
    for kind in ("deposit", "transfer", "withdrawal"):
        # The transfer may empty the source, so fund the withdrawal from the destination.
        inputs = {**case, "source": case["destination"]} if kind == "withdrawal" else case
        record, call = operation(kind, inputs, f"{case['operation_id']}-{kind}")
        call(bank)
        records.append(record)
        assert_state(bank, case["initial_cents"], records, f"after {kind}")
    assert replay(case["initial_cents"], bank.history()) == bank.balances(), "history does not explain balances"


@pytest.mark.smoke
def test_catalog_is_complete():
    assert len({case["id"] for case in CASES}) == len(CASES) == 128
    assert Counter(case["category"] for case in CASES) == dict.fromkeys(CATEGORIES, 16)


@pytest.mark.acceptance
@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_scenario(case):
    category = case["category"]
    if category in ("deposit", "withdrawal", "transfer"):
        check_success(case, category)
    elif category == "insufficient_funds":
        one_cent_over = {**case, "amount_cents": case["initial_cents"][case["source"]] + 1}
        for inputs in (case, one_cent_over):
            check_rejected(inputs, ("withdrawal", "transfer"))
    elif category == "invalid_amount":
        check_rejected(case, ("deposit", "withdrawal", "transfer"))
    elif category == "unknown_account":
        check_rejected(case, ("transfer",))
    elif category == "repeat_operation":
        check_repeat(case)
    elif category == "history_consistency":
        check_history(case)
    else:
        pytest.fail(f"no check for category {category}")
