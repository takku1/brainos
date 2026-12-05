"""Live concept discovery: the doc 99 learner running beside the forest.

Mixin of observatory_server.Engine (cyber runs only). A
DevelopmentalAgent (src cognition.acquisition + cognition.concepts)
acts on a label-free Estate through the metered primitive port
(src capabilities.primitives): every query and intervention is
permitted, held, charged and journaled by kernel governance on a
dedicated "units" budget in the engine's own store. Explicit fixture mode
supplies a taught task every TASK_EVERY-th step. Procedural mode uses only
the existing inquiry policy; neither path establishes open semantic discovery.

Operator-side truth (hidden drivers) is captured by the gates
Evaluator for the readout only: it scores the agent's concepts
(adjusted Rand index) and is never passed to the agent, its port or
the journal. In-memory history is bounded; checkpoints carry the
agent, the world and a short evaluator tail.
"""
import types

from brainos.cognition.concepts import _key
from brainos.kernel.contracts import Refused

STEPS_PER_CYCLE = 2
TASK_EVERY = 4            # every 4th step is a supplied (taught) task
UNITS_CAPACITY = 5_000_000
KEEP = 400                # bounded in-memory receipts / logs / records
SCORE_WINDOW = 300        # recent useful-source queries scored for ARI
WORLD_SEED_OFFSET = 9_100


class DiscoveryMixin:
    def _init_discovery(self, state=None):
        from discovery.development import DevelopmentalAgent
        from discovery.environment import Estate, PrimitivePort
        from discovery.gates import CONFIG, Evaluator
        rt = self.runtime
        bid = (state or {}).get("budget_id")
        try:
            if bid is None:
                raise Refused("no discovery budget yet")
            rt.store.get("budget", bid)
        except Exception:
            bid = rt.budgets.create(rt.principal, {"units": UNITS_CAPACITY})
            self.store.event("discovery-budget-issued", budget=bid,
                             units=UNITS_CAPACITY)
        if state and state.get("world") and state.get("agent"):
            world = Estate.restore(state["world"])
            agent = DevelopmentalAgent.restore(state["agent"])
        else:
            world = Estate(self.seed_start + WORLD_SEED_OFFSET)
            agent = DevelopmentalAgent(
                seed=self.seed_start + WORLD_SEED_OFFSET,
                refine_every=CONFIG["refine_every"],
                complexity_cost=CONFIG["complexity_cost"])
        agent.concepts.max_samples = min(agent.concepts.max_samples, 1024)
        ev = Evaluator(world)
        ev.log = list((state or {}).get("eval_tail", []))
        facade = types.SimpleNamespace(
            store=rt.store, budgets=rt.budgets, authority=rt.authority,
            principal=rt.principal, budget_id=bid)
        self.discovery = {
            "world": world, "agent": agent, "eval": ev, "budget_id": bid,
            "port": PrimitivePort(world, facade, keep=KEEP),
            "recent": list((state or {}).get("recent", [])),
            "refused": None}

    def _discovery_step(self):
        d = getattr(self, "discovery", None)
        if d is None:
            return
        agent, world, ev, port = d["agent"], d["world"], d["eval"], d["port"]
        for _ in range(STEPS_PER_CYCLE):
            try:
                if self.cyber_mode == "fixture" and agent.steps % TASK_EVERY == 0:
                    out = agent.perform_task(port, ev.task(world.tick))
                else:
                    out = agent.inquire(port)
            except Refused as exc:
                d["refused"] = str(exc)
                break
            d["refused"] = None
            d["recent"].append({k: out[k] for k in
                                ("route", "tick", "source", "action", "net")})
        del d["recent"][:-KEEP]
        del ev.log[:-KEEP * 4]
        del world.records[:-KEEP]
        del agent.changes[:-KEEP]

    def _discovery_state(self):
        d = getattr(self, "discovery", None)
        if d is None:
            return None
        return {"version": 1, "budget_id": d["budget_id"],
                "world": d["world"].snapshot(), "agent": d["agent"].snapshot(),
                "eval_tail": d["eval"].log[-SCORE_WINDOW * 2:],
                "recent": d["recent"][-100:]}

    def _discovery_readout(self):
        from discovery.gates import ari
        d = getattr(self, "discovery", None)
        if d is None:
            return None
        agent, world, ev = d["agent"], d["world"], d["eval"]
        snap = agent.concepts.snapshot()
        active = {cid: c for cid, c in snap["concepts"].items()
                  if c["status"] == "active"}
        by_source = {}
        for cid, c in sorted(active.items()):
            by_source.setdefault(c.get("scope"), []).append({
                "id": cid, "members": sorted(c.get("members", [])),
                "provenance": c.get("provenance"),
                "version": c.get("version"), "parents": c.get("parents", [])})
        useful = world._useful
        assign = snap["assignment"].get(useful, {})
        rows = [r for r in ev.log if r["source"] == useful][-SCORE_WINDOW:]
        truth = [r["driver"] for r in rows]
        found = [assign.get(_key(r["value"]), "unassigned") for r in rows]
        recent = d["recent"][-100:]
        try:
            audit = self.runtime.budgets.audit(d["budget_id"])
            units = self.store.get("budget", d["budget_id"])
        except Exception:
            audit, units = {}, {}
        return {
            "steps": agent.steps, "routes": dict(agent.routes),
            "assistance": {"teaching_enabled": self.cyber_mode == "fixture",
                           "retained_taught_steps": agent.routes.get('task', 0),
                           "scope": "synthetic primitive inquiry; not autonomous semantic agenda formation"},
            "tick": world.tick, "sources": list(world.sources),
            "concepts": by_source,
            "changes": agent.changes[-12:],
            "net_per_step": (sum(r["net"] for r in recent) / len(recent)
                             if recent else None),
            "task_share": (sum(r["route"] == "task" for r in recent) / len(recent)
                           if recent else None),
            "source_use": {s: sum(r["source"] == s for r in recent)
                           for s in world.sources},
            "units": {"spent": (units.get("spent") or {}).get("units", 0),
                      "available": (units.get("available") or {}).get("units", 0)},
            "balanced": audit.get("balanced"),
            "refused": d["refused"],
            # Operator-side check (simulator truth, never shown to the agent).
            "external": {"useful_source": useful, "scored": len(rows),
                         "ari": ari(truth, found) if len(rows) >= 2 else None},
        }
