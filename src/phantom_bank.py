"""Phantom Bank v0.1: an intentionally limited demo baseline, not production banking.

Fictional accounts and synthetic data only. All amounts are integer cents.

v0.1 covers the happy path: it carries out each operation as requested and
records it. Not implemented yet: request validation (amounts, accounts,
available funds).
"""


class Bank:
    def __init__(self, initial_cents):
        self._initial = dict(initial_cents)
        self.reset()

    def reset(self):
        """Restore the opening balances and clear the history."""
        self._balances = dict(self._initial)
        self._history = []
        self._operation_ids = set()

    def balances(self):
        return dict(self._balances)

    def history(self):
        return [dict(record) for record in self._history]

    def deposit(self, operation_id, account, amount_cents):
        if operation_id in self._operation_ids:
            return
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        self._balances[account] += amount_cents
        self._record(operation_id, "deposit", None, account, amount_cents)

    def withdraw(self, operation_id, account, amount_cents):
        if operation_id in self._operation_ids:
            return
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        if amount_cents > self._balances[account]:
            raise ValueError("insufficient funds")
        self._balances[account] -= amount_cents
        self._record(operation_id, "withdrawal", account, None, amount_cents)

    def transfer(self, operation_id, source, destination, amount_cents):
        if operation_id in self._operation_ids:
            return
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        if source not in self._balances or destination not in self._balances:
            raise ValueError("unknown account")
        if amount_cents > self._balances[source]:
            raise ValueError("insufficient funds")
        self._balances[source] -= amount_cents
        self._balances[destination] += amount_cents
        self._record(operation_id, "transfer", source, destination, amount_cents)

    def _record(self, operation_id, kind, source, destination, amount_cents):
        self._history.append({
            "operation_id": operation_id,
            "kind": kind,
            "source": source,
            "destination": destination,
            "amount_cents": amount_cents,
        })
        self._operation_ids.add(operation_id)
