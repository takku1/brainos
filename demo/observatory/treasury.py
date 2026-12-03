"""Treasury: the one owner of every budget the Observatory engine uses.

Before this service the engine class carried budget logic beside its
cycle logic: income, reserves, resuming checkpointed pools, retiring
orphans, reclamation and conservation audits. Here they share one owner
with one rule set:

- the training pool keeps one identity across income (Budgets.fund);
- a restore resumes the pools a checkpoint names, never a fresh refill;
- pools nothing live or saved can reach are retired, not left spendable;
- monitors (audit, charged-vs-metered) report and never raise.

The engine's run settings (income, reserve cap, communication and
evidence shares) stay engine state because operators control and
checkpoint them; the treasury reads them through the engine.
"""
import json

from brainos.kernel.contracts import Refused


class Treasury:
    def __init__(self, engine):
        self.e = engine

    # Handles are read through the engine: a restore reopens the run and
    # replaces the store, budgets and training pool.
    store = property(lambda self: self.e.store)
    budgets = property(lambda self: self.e.budgets)

    # ---------------- training pool ----------------
    def reserves(self):
        """Available flops on the live training pool (authoritative)."""
        try:
            rec = self.store.get("budget", self.e.budget_id)
            return int(rec.get("available", {}).get("flops", 0))
        except Exception:
            return 0

    def fund(self, amount):
        """Operator income into the live training pool.

        Budgets.fund keeps one identity, so capacity and lifetime spend
        accumulate on one record. (The demo once minted a fresh budget per
        top-up and carried the reserve over, leaving every predecessor
        still showing its balance: about one orphaned budget per cycle.)
        Returns (reserve before, amount added).
        """
        before = self.reserves()
        self.budgets.fund(self.e.budget_id, "operator", {"flops": amount})
        return before, amount

    def sunlight(self):
        """Recurring income into a bounded reserve, journaled every cycle
        (traceable) but filtered from the live feed (too chatty). Also
        sets this cycle's communication and evidence spending caps."""
        e, f = self.e, self.e.forest
        reg = getattr(e, "organ_reg", None)
        share = (reg.effective_comm_share(e.comm_share)
                 if reg is not None else e.comm_share)
        f.comm_cap = None if share is None else int(share * max(0, e.income))
        f.evidence_cap = (None if e.evidence_share is None else
                          int(e.evidence_share * max(0, e.income)))
        # One transaction: the step's progress mark (doc 124), the income
        # and its journal entry commit together. A step re-executed after
        # an interruption finds its income already paid and is not funded
        # again, so recovery never refills reserves the lost work spent.
        with self.store.transaction():
            due = e.recovery.begin_step()
            if not e.sun_on or e.income <= 0:
                return
            if not due:
                self.store.event("operator-sunlight-withheld", cycle=f.cycle,
                                 step=e.recovery.steps - 1,
                                 reason="paid to work lost to an interruption")
                return
            avail = self.reserves()
            add = min(e.income, max(0, e.reserve_cap - avail))
            if add <= 0:
                return
            self.fund(add)
            self.store.event("operator-sunlight", cycle=f.cycle,
                             step=e.recovery.steps - 1,
                             income=e.income, added=add,
                             reserve_before=avail, cap=e.reserve_cap)

    # ---------------- pool identity across restarts ----------------
    def resume(self, budget_id, role):
        """A checkpointed pool if this store still holds it open, else
        None (journaled) so construction issues a fresh one: a checkpoint
        copied into another store cannot name that store's budgets."""
        if not budget_id:
            return None
        try:
            if not self.store.get("budget", budget_id).get("retired"):
                return budget_id
        except Refused:
            pass
        self.store.event("budget-reissued", role=role, missing=budget_id)
        return None

    def live_ids(self):
        """Pools any live component draws on or a checkpoint can resume,
        with every pool they were carved from."""
        e = self.e
        live = {e.runtime.budget_id, e.budget_id, e.forest.measure_bid,
                getattr(e.runtime, "flops_pool_id", None),
                (getattr(e, "discovery", None) or {}).get("budget_id")}
        live |= self.checkpoint_ids()
        live.discard(None)
        for bid in list(live):
            while bid:
                try:
                    bid = self.store.get("budget", bid).get("parent")
                except Refused:
                    break
                if bid:
                    live.add(bid)
        return live

    def checkpoint_ids(self):
        """Budgets named by any saved checkpoint or the recovery cut: a
        restore may resume them at any time, so they are never orphans."""
        ids = set()
        for path in self.e.ckpt_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            ids.update(data.get(k) for k in (
                "runtime_budget_id", "train_budget_id", "measure_bid"))
            ids.add((data.get("concept_discovery") or {}).get("budget_id"))
        # The in-store recovery cut (doc 124) is a checkpoint too: an open
        # that precedes recovery must not retire the pools it resumes.
        ids |= self.e.recovery.budget_ids()
        return ids

    def retire_orphans(self):
        """Withdraw root pools no live component or checkpoint can reach.

        Earlier builds minted a training pool on every income cycle, and
        every restore issued fresh pools beside the checkpointed ones; each
        abandoned pool still showed spendable available. Budgets.retire
        keeps their figures for lifetime accounting but closes them to
        holds, carves and funding. One transaction for the sweep; a pool
        with a live reservation stays open and is journaled. Returns the
        number retired.
        """
        live = self.live_ids()
        rows = self.store.db.execute(
            "SELECT id FROM records WHERE kind='budget'"
            " AND json_extract(body,'$.parent') IS NULL"
            " AND COALESCE(json_extract(body,'$.retired'),0)=0").fetchall()
        retired = 0
        with self.store.transaction():
            for (bid,) in rows:
                if bid in live:
                    continue
                rec = self.store.get("budget", bid)
                try:
                    retired += self.budgets.retire(
                        bid, rec.get("principal"), reason="orphaned pool")
                except Refused as exc:
                    self.store.event("budget-retire-skipped", budget=bid,
                                     why=str(exc))
        if retired:
            self.store.event("orphan-budgets-retired", count=retired)
        return retired

    # ---------------- housekeeping and monitors ----------------
    def reclaim(self):
        """Remove terminal records: spent or released holdings and
        revoked, expired or foreign-clock permits. Budgets, cells, edges,
        archives and journaled events are never touched."""
        return {"holdings": self.budgets.reclaim(),
                "permits": self.e.auth.reclaim()}

    def audit(self):
        """Conservation on the training pool: available + spent + held
        must equal capacity. A monitor: reports imbalance, never raises."""
        try:
            return self.budgets.audit(self.e.budget_id)
        except Exception:
            return {"balanced": None, "detail": {}, "budgets": 0}

    def charged_vs_metered(self):
        """Charged (ledger truth, always <= issued) vs metered (work
        counters: training inference, measurement and reserve estimates).
        Metered may exceed charged: reserve estimates count capacity
        assumed before refusal gates."""
        try:
            train = self.store.get("budget", self.e.budget_id)
            charged = train.get("spent", {}).get("flops", 0)
            cap = train.get("capacity", {}).get("flops", 0)
        except Exception:
            charged, cap = None, None
        f = self.e.forest
        metered_train = sum(n.flops for n in f.nets) + sum(
            e.flops for e in f.edges.values())
        return {"charged_flops_train": charged,
                "capacity_issued": cap,
                "metered_train_work": metered_train,
                "metered_measured_flops": f.measure_flops,
                "spent_base": self.e.spent_base,
                "note": "charged = ledger (authoritative, <= issued); "
                        "metered = model work counters (may exceed)"}
