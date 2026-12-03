"""Budgets are sunlight: compute allocation under operator-issued caps.

Capacity enters only through operator funding; developmental code can
spend and hold but never mint. Holds are transactional reservations;
charges consume them.
"""
import json
import time

from .contracts import Refused, quantities, require_owner, uid

KERNEL = "_kernel"

# A pool and every budget carved beneath it. CROSS JOIN fixes the loop
# order (SQLite honours it): each recursive step probes idx_budget_parent
# and the final read uses the (kind, id) primary key, so the cost scales
# with the subtree, not with every budget in the store. UNION dedupes, so
# a malformed parent cycle still terminates.
SUBTREE_SQL = (
    "WITH RECURSIVE sub(id) AS ("
    " SELECT ?"
    " UNION"
    " SELECT r.id FROM sub CROSS JOIN records r"
    "  ON r.kind = 'budget' AND json_extract(r.body, '$.parent') = sub.id)"
    " SELECT r.body FROM sub CROSS JOIN records r"
    "  ON r.kind = 'budget' AND r.id = sub.id")


class Budgets:
    def __init__(self, store, clock=time.time, operators=frozenset({"operator"})):
        self.store = store
        self.clock = clock
        self.operators = frozenset(operators) | {KERNEL}
        # Budgets own their records' query shape: parent links (audit
        # subtree walks) and holding state (live-reservation scans).
        with store.mutex:
            store.db.executescript(
                "CREATE INDEX IF NOT EXISTS idx_budget_parent ON records("
                " json_extract(body, '$.parent')) WHERE kind = 'budget';"
                "CREATE INDEX IF NOT EXISTS idx_holding_state ON records("
                " json_extract(body, '$.state')) WHERE kind = 'holding';")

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

    def carve(self, source_bid, principal, capacity, *,
              issued_by="operator"):
        """Create a child budget funded FROM a parent pool, not minted.

        The capacity is deducted from the parent's available immediately;
        afterwards the child is independent (own holds/charges/releases).
        Units must match: every carved key must exist in the parent with
        sufficient available, so ticks can never fund flops or vice
        versa. The parent link is recorded for conservation audits.
        """
        if issued_by not in self.operators:
            raise Refused("only an operator may issue funding")
        capacity = quantities(capacity)
        key = uid()
        with self.store.transaction():
            source = self.store.get("budget", source_bid)
            require_owner(source, principal)
            _require_open(source)
            for k, v in capacity.items():
                if source["available"].get(k, 0) < v:
                    raise Refused("parent pool cannot cover carve-out")
                source["available"][k] -= v
            self.store.put("budget", key, {
                "id": key, "principal": principal,
                "capacity": dict(capacity),
                "available": dict(capacity),
                "spent": {k: 0 for k in capacity},
                "issued_by": issued_by, "parent": source_bid})
            self.store.put("budget", source_bid, source)
            self.store.event("budget-carved", budget=key,
                             parent=source_bid)
        return key

    def audit(self, root_bid):
        """Conservation check over a pool subtree.

        Every unit of root capacity must be exactly one of: still
        available at some descendant, reserved in a live holding, or
        spent. Minted roots (parent None) and carved children unify
        here: legacy records without a parent link count as roots.
        Returns a breakdown with a balanced flag; never raises on
        imbalance, so monitors can report instead of crash.
        """
        # Decode only this pool's subtree (see SUBTREE_SQL).
        budgets = {r["id"]: r for r in self._subtree_records(root_bid)}
        # Only live reservations can hold units; terminal holdings carry
        # zero remaining by construction, so they are filtered in SQLite.
        holdings = self.store.find("holding", state="HELD")
        if root_bid not in budgets:
            raise Refused("no such budget")
        subtree = set(budgets)
        root = budgets[root_bid]
        keys = set(root.get("capacity", {}))
        held = {k: 0 for k in keys}
        for h in holdings:
            if h.get("state") == "HELD" and h.get("budget") in subtree:
                for k, v in h.get("remaining", {}).items():
                    if k in held:
                        held[k] += v
        accounted = {k: 0 for k in keys}
        for bid in subtree:
            rec = budgets[bid]
            for k in keys:
                accounted[k] += rec.get("available", {}).get(k, 0)
                accounted[k] += rec.get("spent", {}).get(k, 0)
        balanced = True
        detail = {}
        for k in keys:
            total = accounted[k] + held[k]
            ok = total == root.get("capacity", {}).get(k, 0)
            balanced = balanced and ok
            detail[k] = {"capacity": root["capacity"][k],
                         "accounted": accounted[k],
                         "held": held[k], "ok": ok}
        return {"balanced": balanced, "detail": detail,
                "budgets": len(subtree)}

    def _subtree_records(self, root_bid):
        return [json.loads(body) for (body,) in
                self.store.db.execute(SUBTREE_SQL, (root_bid,))]

    def fund(self, budget, principal, amount, *, issued_by="operator"):
        """Operator income into an EXISTING budget (no new record).

        Minting stays operator-only and journaled, but the pool keeps
        one identity across funding cycles: lifetime spend accumulates
        on one record instead of stranding history across abandoned
        budgets (Gate A finding on demo `_fund`). Returns the new
        available vector.
        """
        if issued_by not in self.operators:
            raise Refused("only an operator may issue funding")
        amount = quantities(amount)
        with self.store.transaction():
            record = self.store.get("budget", budget)
            require_owner(record, principal)
            _require_open(record)
            for k, v in amount.items():
                record["capacity"][k] = record.get("capacity", {}).get(k, 0) + v
                record["available"][k] = record.get("available", {}).get(k, 0) + v
            self.store.put("budget", budget, record)
            self.store.event("budget-funded", budget=budget,
                             amount=dict(amount))
            return dict(record["available"])

    def hold(self, budget, principal, amount, *, attempt=None, started=False):
        """Reserve capacity. The holding records its owning Store session and
        phase (``reserved`` until work begins; ``started`` when the caller
        begins work in this same transaction) plus an optional governed-job
        ``attempt`` that owns its settlement (ADR 0021)."""
        amount = quantities(amount)
        with self.store.transaction():
            record = self.store.get("budget", budget)
            require_owner(record, principal)
            _require_open(record)
            for k, v in amount.items():
                if record["available"].get(k, 0) < v:
                    raise Refused("insufficient budget")
                record["available"][k] -= v
            hold_id = uid()
            body = {"id": hold_id, "budget": budget, "remaining": dict(amount),
                    "state": "HELD", "session": self.store.session,
                    "phase": "started" if started else "reserved"}
            if attempt is not None:
                body["attempt"] = attempt
            self.store.put("holding", hold_id, body)
            self.store.put("budget", budget, record)
            self.store.event("budget-held", budget=budget, hold=hold_id)
            return hold_id

    def start(self, hold_id):
        """Record durably that work against this reservation has begun.

        Must commit before the work runs: recovery releases a ``reserved``
        hold in full, so a crash after work began but before this record
        would refund consumed resources. Idempotent.
        """
        with self.store.transaction():
            holding = self.store.get("holding", hold_id)
            if holding["state"] != "HELD":
                raise Refused("holding not startable")
            if holding.get("phase") != "started":
                holding["phase"] = "started"
                self.store.put("holding", hold_id, holding)

    def reconcile_abandoned(self, holds=None, *, include_current=False):
        """Settle reservations with no live owner, from durable evidence only.

        The one settler for holdings outside a running governed-job attempt
        (``reconcile_job`` owns those). Called on Runtime open and by
        undo-to-cut recovery; never decides from age or restart alone:

        - current session (unless ``include_current``): preserved
        - phase ``reserved``: released in full; no work began
        - phase ``started``: remainder charged; attempted work is expenditure
        - no phase or session (pre-ADR-0021 record): charged; no evidence,
          no refund

        Journals ``settled-abandoned`` per hold, distinct from measured
        consumption. Settled holdings are terminal, so repeating is a no-op.
        Returns ``[{holding, budget, action, charged, released, evidence}]``.
        """
        settled = []
        with self.store.transaction():
            if holds is None:
                candidates = self.store.find("holding", state="HELD")
            else:
                candidates = []
                for key in holds:
                    try:
                        candidates.append(self.store.get("holding", key))
                    except Refused:
                        continue
            for holding in sorted(candidates, key=lambda h: h["id"]):
                if holding.get("state") != "HELD":
                    continue
                session = holding.get("session")
                if session == self.store.session and not include_current:
                    continue
                attempt = holding.get("attempt")
                if attempt is not None and self._attempt_running(attempt):
                    continue
                phase = holding.get("phase") if session is not None else None
                remaining = {k: v for k, v in holding["remaining"].items() if v}
                if phase == "reserved" or not remaining:
                    self.release(holding["id"])
                    action, charged, released = "released", {}, remaining
                else:
                    self.charge(holding["id"], remaining)
                    action, charged, released = "charged", remaining, {}
                evidence = phase or "legacy"
                self.store.event("settled-abandoned", hold=holding["id"],
                                 budget=holding["budget"], action=action,
                                 charged=charged, evidence=evidence)
                settled.append({"holding": holding["id"], "budget": holding["budget"],
                                "action": action, "charged": charged,
                                "released": released, "evidence": evidence})
        return settled

    def _attempt_running(self, key):
        row = self.store.db.execute(
            "SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (key,)).fetchone()
        return bool(row) and self.store.get("governed-job", key).get("status") == "running"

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

    def retire(self, budget, principal, *, reason="", issued_by="operator"):
        """Close a pool for good without rewriting its history.

        A retired budget keeps its capacity, available and spent figures,
        so lifetime accounting and conservation audits are unchanged, but
        it can never again be held against, carved from or funded. Its
        remaining available is stranded on purpose: retirement is how an
        operator withdraws an abandoned pool from circulation. Refused
        while the pool, or any budget carved beneath it, still holds a
        live reservation. Idempotent.
        """
        if issued_by not in self.operators:
            raise Refused("only an operator may retire funding")
        with self.store.transaction():
            record = self.store.get("budget", budget)
            require_owner(record, principal)
            if record.get("retired"):
                return False
            subtree = {r["id"] for r in self._subtree_records(budget)}
            for h in self.store.find("holding", state="HELD"):
                if h.get("budget") in subtree:
                    raise Refused("budget has live reservations")
            record["retired"] = True
            self.store.put("budget", budget, record)
            self.store.event("budget-retired", budget=budget,
                             reason=reason, stranded=dict(record["available"]))
            return True

    def holding_counts(self):
        """Stored holdings: {"live": HELD reservations, "terminal": SPENT
        or RELEASED, kept until reclaim()}. Counted in SQLite."""
        live, total = self.store.db.execute(
            "SELECT COALESCE(SUM(json_extract(body,'$.state') = 'HELD'), 0),"
            " COUNT(*) FROM records WHERE kind='holding'").fetchone()
        return {"live": live, "terminal": total - live}

    def reclaim(self):
        """Delete terminal holdings (SPENT or RELEASED).

        Terminal holdings carry zero remaining by construction: charge
        marks SPENT only when every unit is consumed, release zeroes
        the remainder before marking RELEASED. Deleting them cannot
        move funds, so conservation audits are unaffected; the
        journaled events remain as the spend history. Live HELD
        reservations are never touched. Returns the count removed.
        """
        removed = 0
        # One transaction for the whole sweep: Store.delete joins it
        # (re-entrant), so the sweep is all-or-nothing and commits once
        # instead of once per record (observed live: ~10^5 holdings
        # deleted one commit at a time held the engine for minutes).
        with self.store.transaction():
            for state in ("SPENT", "RELEASED"):
                for h in self.store.find("holding", state=state):
                    if any(h.get("remaining", {}).values()):
                        continue
                    self.store.delete("holding", h["id"])
                    removed += 1
        return removed


def _require_open(record):
    if record.get("retired"):
        raise Refused("budget is retired")
