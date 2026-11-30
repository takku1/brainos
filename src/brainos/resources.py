"""Budgets are sunlight: compute allocation under operator-issued caps.

Capacity enters only through operator funding; developmental code can
spend and hold but never mint. Holds are transactional reservations;
charges consume them.
"""
import time

from .contracts import Refused, quantities, require_owner, uid

KERNEL = "_kernel"


class Budgets:
    def __init__(self, store, clock=time.time, operators=frozenset({"operator"})):
        self.store = store
        self.clock = clock
        self.operators = frozenset(operators) | {KERNEL}

    def create(self, principal, capacity, *, issued_by="operator"):
        if issued_by not in self.operators:
            raise Refused("only an operator may issue funding")
        capacity = quantities(capacity)
        key = uid()
        with self.store.transaction():
            self.store.put("budget", key, {
                "id": key, "principal": principal, "capacity": capacity,
                "available": dict(capacity),
                "spent": {k: 0 for k in capacity}, "issued_by": issued_by})
            self.store.event("budget-created", budget=key)
        return key

    def hold(self, budget, principal, amount):
        amount = quantities(amount)
        with self.store.transaction():
            record = self.store.get("budget", budget)
            require_owner(record, principal)
            for k, v in amount.items():
                if record["available"].get(k, 0) < v:
                    raise Refused("insufficient budget")
                record["available"][k] -= v
            hold_id = uid()
            self.store.put("holding", hold_id, {
                "id": hold_id, "budget": budget, "remaining": dict(amount),
                "state": "HELD"})
            self.store.put("budget", budget, record)
            self.store.event("budget-held", budget=budget, hold=hold_id)
            return hold_id

    def charge(self, hold_id, amount):
        amount = quantities(amount)
        with self.store.transaction():
            holding = self.store.get("holding", hold_id)
            if holding["state"] != "HELD":
                raise Refused("holding not chargeable")
            budget = self.store.get("budget", holding["budget"])
            for k, v in amount.items():
                if holding["remaining"].get(k, 0) < v:
                    raise Refused("charge exceeds holding")
                holding["remaining"][k] -= v
                budget["spent"][k] = budget.get("spent", {}).get(k, 0) + v
            if all(v == 0 for v in holding["remaining"].values()):
                holding["state"] = "SPENT"
            self.store.put("holding", hold_id, holding)
            self.store.put("budget", budget["id"], budget)
            self.store.event("budget-charged", hold=hold_id)

    def release(self, hold_id):
        """Return unspent held capacity to the budget.

        A refused or abandoned reservation must never strand the
        available it deducted at hold time. Spent amounts stay spent.
        """
        with self.store.transaction():
            holding = self.store.get("holding", hold_id)
            if holding["state"] != "HELD":
                raise Refused("holding not releasable")
            budget = self.store.get("budget", holding["budget"])
            for k, v in holding["remaining"].items():
                budget["available"][k] = budget["available"].get(k, 0) + v
            holding["remaining"] = {k: 0 for k in holding["remaining"]}
            holding["state"] = "RELEASED"
            self.store.put("holding", hold_id, holding)
            self.store.put("budget", budget["id"], budget)
            self.store.event("budget-released", hold=hold_id)
