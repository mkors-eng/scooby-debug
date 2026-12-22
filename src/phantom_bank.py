"""Phantom Bank v0.1: an intentionally limited demo baseline, not production banking.

Fictional accounts and synthetic data only. All amounts are integer cents.

v0.1 covers the happy path: it carries out each operation as requested and
records it. Amounts must be positive and operation IDs must not repeat. Not
implemented yet: full request validation (accounts, available funds).
"""


class Bank:
    def __init__(self, initial_cents):
        self._initial = dict(initial_cents)
        self.reset()

    def reset(self):
        """Restore the opening balances and clear the history."""
        self._balances = dict(self._initial)
        self._history = []

    def balances(self):
        return dict(self._balances)

    def history(self):
        return [dict(record) for record in self._history]

    def deposit(self, operation_id, account, amount_cents):
        self._require_new(operation_id)
        self._require_positive(amount_cents)
        self._balances[account] += amount_cents
        self._record(operation_id, "deposit", None, account, amount_cents)

    def withdraw(self, operation_id, account, amount_cents):
        self._require_new(operation_id)
        self._require_positive(amount_cents)
        if amount_cents > self._balances[account]:
            raise ValueError("insufficient funds")
        self._balances[account] -= amount_cents
        self._record(operation_id, "withdrawal", account, None, amount_cents)

    def transfer(self, operation_id, source, destination, amount_cents):
        self._require_new(operation_id)
        self._require_positive(amount_cents)
        if destination not in self._balances:
            raise ValueError("unknown destination account")
        if amount_cents > self._balances[source]:
            raise ValueError("insufficient funds")
        self._balances[source] -= amount_cents
        self._balances[destination] += amount_cents
        self._record(operation_id, "transfer", source, destination, amount_cents)

    def _require_new(self, operation_id):
        if any(record["operation_id"] == operation_id for record in self._history):
            raise ValueError("repeated operation_id")

    def _require_positive(self, amount_cents):
        if amount_cents <= 0:
            raise ValueError("amount_cents must be positive")

    def _record(self, operation_id, kind, source, destination, amount_cents):
        self._history.append({
            "operation_id": operation_id,
            "kind": kind,
            "source": source,
            "destination": destination,
            "amount_cents": amount_cents,
        })
