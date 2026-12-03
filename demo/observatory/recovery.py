"""Recovery: the Observatory's recovery cut and its crash recovery (doc 124).

The engine keeps its organism in memory and its ledger in the Store, which
commits many times per cycle. A JSON checkpoint written every 25 cycles
therefore described cycle N while the store could be at N + k (a torn cut).
This service closes that gap with the kernel's undo-to-cut log
(``brainos.kernel.recovery``):

- ``commit()`` publishes the engine's owner payload as the store's recovery
  cut, atomically with emptying the undo log.
- ``begin_step()`` runs at the start of every step, inside the sunlight
  transaction. It records the step's clock and income cursor outside the
  rewindable records, and reports whether this step's income is still due.
- ``recover()`` rewinds every record touched since the cut, settles money
  forward (spend stays spent, income stays received, reservations of lost
  work are settled once), and restores the payload. The clock resumes past
  every value the lost work could have stamped, and a re-executed step
  never collects income a lost step already collected.
"""
import json

from brainos.kernel.contracts import Refused
from brainos.kernel.recovery import RecoveryLog

from ._shared import _clean, _int


class Recovery:
    def __init__(self, engine):
        self.e = engine
        # Logical steps begun on this organism (one per advance/intent
        # tick). Income is keyed by step, so it is granted once per step
        # no matter how many times an interrupted step is re-executed.
        self.steps = 0
        self._log = None

    @property
    def log(self):
        """The current store's log. A restore reopens the store, so the log
        follows it; it is first attached at a committed boundary (the
        orphan sweep at the end of every open reads ``budget_ids``)."""
        store = self.e.store
        if self._log is None or self._log.store is not store:
            self._log = RecoveryLog(store)
        return self._log

    # ---------------- every step ----------------
    def begin_step(self):
        """Record this step's progress; True when its income is still due.

        Must run inside the transaction that funds the step, so the income
        and the cursor that says it was paid commit together.
        """
        e = self.e
        if not e.store.db.in_transaction:
            raise Refused("step progress must share the income transaction")
        log = self.log
        prior = log.progress() or {}
        step = self.steps
        paid_through = _int(prior.get("income_through", -1), -1)
        due = step > paid_through
        log.note_progress({
            "step": step, "cycle": e.forest.cycle,
            "clock": max(float(e._rt_clock),
                         float(prior.get("clock", e._rt_clock))),
            "income_through": max(step, paid_through)})
        self.steps = step + 1
        return due

    def clock_floor(self):
        """Lowest clock a restore may resume at: past every value a step
        recorded in this store could have stamped (a step advances the
        clock by exactly 1.0 after its progress is noted). 0.0 when the
        store has no progress mark."""
        prog = self.log.progress()
        if not prog:
            return 0.0
        return float(prog.get("clock", 0.0)) + 1.0

    def continue_after_import(self):
        """After a named JSON restore: continue the step counter past every
        step already funded in this store, so an imported checkpoint is
        funded like a new run (legacy semantics) and never re-collects a
        step's income twice."""
        prog = self.log.progress() or {}
        self.steps = max(self.steps,
                         _int(prog.get("income_through", -1), -1) + 1)

    # ---------------- the cut ----------------
    def commit(self):
        """Publish the engine's current state as the recovery cut. Call at
        a step boundary; returns the cut's journal sequence number."""
        e = self.e
        with e.lock:
            data = e._checkpoint_data()
            data["recovery_steps"] = self.steps
            payload = json.dumps(_clean(data), allow_nan=False)
            meta = {"cycle": e.forest.cycle, "steps": self.steps,
                    "clock": e._rt_clock,
                    "budget_ids": sorted(_payload_budget_ids(data))}
            return self.log.commit_cut(payload, meta)

    def cut(self):
        return self.log.cut()

    def budget_ids(self):
        """Pools the recovery cut names: a recovery may resume them."""
        cut = self.log.cut()
        return set(cut["meta"].get("budget_ids") or []) if cut else set()

    def recover(self):
        """Return to the recovery cut after an interruption at any point.

        Returns the journaled rewind report plus where the organism
        resumed (cycle, clock, step).
        """
        with self.e.lock:
            report = self.rewind()
            report.update(self.restore_cut())
            return report

    def rewind(self):
        """Store half of recovery: rewind every record touched since the
        cut and settle money, in one transaction (see
        ``RecoveryLog.recover``). Afterwards the store's records are the
        cut's, money excepted, and the in-memory organism is stale until
        ``restore_cut`` runs. Repeatable: a second call finds an empty
        undo log and only journals that."""
        with self.e.lock:
            self.log.load()     # refuse before touching anything if corrupt
            return self.log.recover(self.e.budgets)

    def restore_cut(self):
        """Memory half of recovery: restore the cut's payload. The clock
        resumes at the store's high-water mark; the step counter returns to
        the cut, so re-executed steps find their income already paid."""
        e = self.e
        with e.lock:
            cut, payload = self.log.load()
            data = _clean(json.loads(payload))
            steps = _int(data.get("recovery_steps", cut["meta"].get("steps")))
            e._restore_data(data)
            self.steps = steps
            return {"cycle": e.forest.cycle, "clock": e._rt_clock,
                    "steps": steps}

def _payload_budget_ids(data):
    ids = {data.get("runtime_budget_id"), data.get("train_budget_id"),
           data.get("measure_bid"),
           (data.get("concept_discovery") or {}).get("budget_id")}
    ids.discard(None)
    return ids
