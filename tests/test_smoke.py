"""Baseline smoke tests: ordinary operations with hand-calculated results."""
import pytest

from phantom_bank import Bank

pytestmark = pytest.mark.smoke


@pytest.fixture
def bank():
    return Bank({"A": 1000, "B": 250})


def test_opening_state(bank):
    assert bank.balances() == {"A": 1000, "B": 250}
    assert bank.history() == []


def test_deposit(bank):
    bank.deposit("op-1", "B", 75)
    assert bank.balances() == {"A": 1000, "B": 325}


def test_withdrawal(bank):
    bank.withdraw("op-1", "A", 400)
    assert bank.balances() == {"A": 600, "B": 250}


def test_full_balance_can_be_withdrawn(bank):
    bank.withdraw("op-1", "A", 1000)
    assert bank.balances() == {"A": 0, "B": 250}


def test_transfer(bank):
    bank.transfer("op-1", "A", "B", 300)
    assert bank.balances() == {"A": 700, "B": 550}


def test_history_is_ordered_and_complete(bank):
    bank.deposit("op-1", "B", 75)
    bank.withdraw("op-2", "A", 400)
    bank.transfer("op-3", "A", "B", 300)
    assert bank.history() == [
        {"operation_id": "op-1", "kind": "deposit", "source": None, "destination": "B", "amount_cents": 75},
        {"operation_id": "op-2", "kind": "withdrawal", "source": "A", "destination": None, "amount_cents": 400},
        {"operation_id": "op-3", "kind": "transfer", "source": "A", "destination": "B", "amount_cents": 300},
    ]


def test_reset_restores_opening_state(bank):
    bank.transfer("op-1", "A", "B", 300)
    bank.reset()
    assert bank.balances() == {"A": 1000, "B": 250}
    assert bank.history() == []
    bank.transfer("op-1", "A", "B", 300)
    assert bank.balances() == {"A": 700, "B": 550}


def test_banks_are_isolated():
    opening = {"A": 10}
    first, second = Bank(opening), Bank(opening)
    first.deposit("op-1", "A", 5)
    assert second.balances() == {"A": 10}
    assert opening == {"A": 10}
