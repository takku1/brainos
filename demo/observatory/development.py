"""Measured development of the live cyber forest (src ForestDevelopment).

Mixin of observatory_server.Engine. The general src DevelopmentLoop
decides structural change from measured pressures (interference,
redundancy, low value, saturation, divergence) and trials it before
keeping it. This mixin adds only the demo-side pieces:

- the data source: learner-visible campaign blocks from the live
  environment, deterministic per (campaign, tag, window), never a
  sealed QUAL seed;
- the responsibilities: the ResponsibilityRouter's campaign owners,
  handed in each window and written back when development changed them;
- the cadence, reserve gating (OrganismRegulator defer-growth) and the
  operation feed.

The legacy demo controllers (devops.py, division.py, creation.py) stay
available as the explicit comparison arm: ``development="legacy"``.
"""
from ._shared import _guard_seed

DEV_SEED_OFFSET = 700_000   # far from the live cycle seeds
DEV_EVERY = 12              # cycles between development windows
_TAGS = {"dev-train": 0, "dev-eval": 1, "dev-select": 2, "distill": 3}


class MeasuredDevelopmentMixin:
    def _init_measured_development(self):
        from brainos.ecology.forest_development import ForestDevelopment
        f = self.forest
        self.develop = ForestDevelopment(
            f, self.runtime, self._development_data,
            budget_fraction=0.05, max_window_flops=1_500_000,
            probe_n=30, persist=2, max_cells=self._development_cap(), integrated=True,
            topology=True, comparative=True)
        self.develop.note_ids(n.id for n in f.nets)
        self.develop.note_ids(r.get("child") for r in self._lineage_records())
        self.dev_every = DEV_EVERY

    def _development_cap(self):
        cap = getattr(self, "pop_cap", None)
        return int(cap()) if cap is not None else 8

    def _development_data(self, key, tag, n, window):
        seed = (self.seed_start + DEV_SEED_OFFSET + 3 * int(window or 0)
                + _TAGS.get(tag, 2))
        _guard_seed(seed)
        train, probe = self.forest.seasons.train_block(key, seed, salt=11)
        return list(train if tag == "dev-train" else probe)[:n]

    def _lineage_records(self):
        """Durable lineage from the store (governed spawns write it)."""
        try:
            return list(self.store.find("lineage"))
        except Exception:
            return []

    def _measured_development_step(self):
        dev = getattr(self, "develop", None)
        f = self.forest
        if dev is None or f.cycle == 0 or f.cycle % self.dev_every:
            return None
        reg = getattr(self, "organ_reg", None)
        defer_population = (reg is not None and reg.auto_regulate
                            and getattr(reg, 'defer_growth', False))
        router = getattr(self, "router", None)
        owners = ({k: list(v) for k, v in router.owners.items()}
                  if router is not None else
                  {r: [n.id for n in f.nets] for r in
                   dict.fromkeys(f.seasons.schedule())})
        current = owners
        owners = dev.expire_delegations(f.cycle // self.dev_every, owners)
        if router is not None and owners != current:
            router.owners.update(owners)
            router.reconcile(f, f.cycle)
        dev.loop.max_cells = self._development_cap()
        if defer_population:
            dev.loop.max_cells = min(dev.loop.max_cells, len(f.nets))
        report = dev.step(f.cycle // self.dev_every, owners)
        entry = report.get("entry") or {}
        if report.get("refused"):
            self.console.op("development-refused", why=str(report["refused"])[:160])
        kept = entry.get("kept")
        if kept:
            self.console.op("development-" + str(kept[0]),
                     node=str(kept[1]) if len(kept) > 1 else "",
                     spawned=",".join(report["spawned"]),
                     retired=",".join(report["retired"]),
                     flops=report["flops"])
        if router is not None and report.get("ran"):
            live = set(f.by_id)
            for key, cells in report["owners"].items():
                cells = [c for c in cells if c in live]
                if cells and cells != router.owners.get(key):
                    router.owners[key] = cells
            router.reconcile(f, f.cycle)
        return report

    def _development_readout(self):
        dev = getattr(self, "develop", None)
        if dev is None:
            return None
        loop = dev.loop
        last = dev.history[-1] if dev.history else None
        return {
            "mode": "measured",
            "comparison_policy": dev.comparison_policy(),
            "every": self.dev_every,
            "max_cells": loop.max_cells,
            "flops_charged": dev.flops_charged,
            "flops_unfunded": dev.flops_unfunded,
            "needs": [dict(r) for r in dev.needs],
            "decision": (last or {}).get('entry'),
            "pressures": [list(p) for p in
                          ((last or {}).get("entry") or {}).get("pressures", [])],
            "windows": [{
                "window": r["window"], "ran": r["ran"],
                "kept": list((r.get("entry") or {}).get("kept") or []) or None,
                "tried": [list(t) for t in (r.get("entry") or {}).get("tried", [])][-4:],
                "spawned": r["spawned"], "retired": r["retired"],
                "flops": r["flops"], "refused": r["refused"],
                "stage": r.get('stage', 'legacy-unreported')}
                for r in dev.history[-12:]],
        }
