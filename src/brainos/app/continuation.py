"""Opt-in common cuts for explicitly declared, single-writer compositions.

Trusted setup provides owner adapters and executable factories. This module
never imports callbacks from saved data, creates funding, or replaces a live DB.
All profile mutations must hold ``barrier`` (the existing Store mutex).
"""

import hashlib
import json
import math
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path

from ..kernel.contracts import Refused, encode


class LogicalClock:
    def __init__(self, now=0):
        self.restore_state(now)

    def __call__(self):
        return self.now

    def snapshot_state(self):
        return self.now

    def restore_state(self, now):
        if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
            raise Refused("finite logical clock required")
        self.now = now


class Continuation:
    """A named owner set, not an automatic discovery of arbitrary Python state."""

    def __init__(self, runtime, profile):
        if not isinstance(profile, str) or not profile:
            raise Refused("named continuation profile required")
        self.runtime = runtime
        self.store = runtime.store
        self.barrier = self.store.mutex
        self.profile = profile
        self.owners = {}
        self.required_owners = set()
        self.population = None
        self.poisoned = False

    def register(self, name, schema, snapshot, restore):
        if not isinstance(name, str) or not name or name in self.owners:
            raise Refused("unique named owner required")
        if type(schema) is not int or schema < 1 or not callable(snapshot) or not callable(restore):
            raise Refused("versioned trusted owner adapters required")
        self.owners[name] = (schema, snapshot, restore)

    def _snapshot(self):
        if self.poisoned:
            raise Refused("owner rollback failed; discard this runtime")
        if not self.required_owners <= set(self.owners):
            raise Refused("continuation profile is missing a required owner")
        state = {
            name: {"schema": schema, "state": deepcopy(snapshot())}
            for name, (schema, snapshot, _) in self.owners.items()
        }
        # Round trip now, before publishing anything; reject NaN, functions, etc.
        return json.loads(encode(state))

    def _validate(self, state):
        if set(state) != set(self.owners):
            raise Refused("continuation owner set mismatch")
        if any(state[k]["schema"] != v[0] for k, v in self.owners.items()):
            raise Refused("continuation owner schema mismatch")

    def _restore(self, state):
        self._validate(state)
        for name, (_, _, restore) in self.owners.items():
            restore(deepcopy(state[name]["state"]))

    def _rollback(self, state):
        try:
            self._restore(state)
        except BaseException:
            self.poisoned = True
            raise

    def _identity(self):
        rt = self.runtime
        return {
            "profile": self.profile,
            "principal": rt.principal,
            "budget": rt.budget_id,
            "flops_pool": rt.flops_pool_id,
        }

    def _frame(self):
        return {"schema": 1, "identity": self._identity(), "owners": self._snapshot()}

    def persist(self):
        """Trusted kernel hook: persist owner state inside an existing transaction."""
        if not self.store.db.in_transaction:
            raise Refused("owner cut must share its ledger transaction")
        frame = self._frame()
        frame["head"] = self._head()
        self.store.put("continuation", self.profile, frame)

    def bind_jobs(self):
        """Opt in Activities whose handlers obey the staged Store-only protocol.

        Execution snapshots must use durable competence during a promotion,
        before Activities reattaches the in-memory Cell after COMMIT.
        """
        if getattr(self.runtime, "job_checkpoint", None) is not None:
            raise Refused("runtime already has a job checkpoint owner")
        execution = self._snapshot().get("execution", {}).get("state", {})
        if not execution.get("durable_competence"):
            raise Refused("paid jobs require durable competence in the execution profile")
        self.runtime.job_checkpoint = self.persist

    @contextmanager
    def metadata_transition(self, key):
        """Atomic reversible bookkeeping; no computation or external effects.

        Existing operation-bound authority checks still belong to data owners.
        This method does not itself authorize lifecycle operations.
        """
        with self.barrier:
            before = self._snapshot()
            try:
                with self.store.transaction():
                    yield
                    self.store.event("continuation-transition", profile=self.profile, key=key)
                    self.persist()
            except BaseException:
                self._rollback(before)
                raise

    def _head(self):
        row = self.store.db.execute(
            "SELECT seq,checksum FROM events ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        return list(row) if row else [0, "genesis"]

    def restore_committed(self):
        """Restore the latest metadata frame only at its matching ledger head.

        Later unqualified writes force refusal; do not rewind them.
        """
        with self.barrier:
            frame = self.store.get("continuation", self.profile)
            if frame["schema"] != 1 or frame["identity"] != self._identity():
                raise Refused("continuation identity mismatch")
            if frame["head"] != self._head():
                raise Refused("ledger advanced beyond owner cut")
            before = self._snapshot()
            try:
                self._restore(frame["owners"])
            except BaseException:
                self._rollback(before)
                raise

    def capture(self, destination):
        """Publish state and SQLite backup together; never replace an existing cut."""
        destination = Path(destination)
        with self.barrier:
            if self.store.db.in_transaction:
                raise Refused("capture requires a committed boundary")
            if destination.exists():
                raise Refused("continuation destination already exists")
            destination.parent.mkdir(parents=True, exist_ok=True)
            stage = Path(tempfile.mkdtemp(prefix=".cut-", dir=destination.parent))
            try:
                frame = self._frame()
                frame["head"] = self._head()
                target = sqlite3.connect(stage / "runtime.db")
                try:
                    self.store.db.backup(target)
                    if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                        raise Refused("continuation database integrity failure")
                finally:
                    target.close()
                frame["database_sha256"] = _file_hash(stage / "runtime.db")
                _write_sync(stage / "state.json", encode(frame))
                _write_sync(
                    stage / "manifest.json",
                    encode({"schema": 1, "state_sha256": _file_hash(stage / "state.json")}),
                )
                os.rename(stage, destination)
            finally:
                if stage.exists():
                    shutil.rmtree(stage)
            return frame

    @staticmethod
    def inspect(source):
        """Verify a cut before trusted setup opens its DB or restores any owners."""
        source = Path(source)
        manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
        if manifest["schema"] != 1 or manifest["state_sha256"] != _file_hash(source / "state.json"):
            raise Refused("continuation state checksum mismatch")
        frame = json.loads((source / "state.json").read_text(encoding="utf-8"))
        if frame["schema"] != 1 or frame["database_sha256"] != _file_hash(source / "runtime.db"):
            raise Refused("continuation database checksum mismatch")
        return frame

    def restore_capture(self, frame):
        """After opening a verified copied DB with resume_budget_id, attach owners."""
        with self.barrier:
            if frame["identity"] != self._identity() or frame["head"] != self._head():
                raise Refused("continuation identity or ledger mismatch")
            before = self._snapshot()
            try:
                self._restore(frame["owners"])
            except BaseException:
                self._rollback(before)
                raise


def _file_hash(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _write_sync(path, text):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())


def register_execution(profile, clock, cell_factories, edge_factory, *, durable_competence=False):
    """Attach the Runtime execution owners; factories are trusted setup code.

    Factories must be pure and rebuild exactly the supplied identity/kind.
    No add_cell() calls occur on restore, so deadlines and journals don't reset.
    """
    import random
    from collections import deque

    from ..ecology.medium import Medium

    rt = profile.runtime
    if rt.clock is not clock:
        raise Refused("execution profile requires its runtime's controlled clock")
    sch = rt.scheduler

    def edge_snap(edge):
        return {
            "id": edge.id,
            "source": edge.source,
            "target": edge.target,
            "snapshot": edge.snapshot(),
            "fixed": edge.fixed,
        }

    def snapshot():
        sun = sch.sunlight
        med = sch.medium
        cells = {cid: cell.checkpoint() for cid, cell in sch.cells.items()}
        if durable_competence and sch.activities is not None:
            for cid, snap in cells.items():
                if rt.store.db.execute(
                    "SELECT 1 FROM records WHERE kind='activity-competence' AND id=?", (cid,)
                ).fetchone():
                    snap["params"] = deepcopy(sch.activities._get("competence", cid)["params"])
        return {
            "cells": cells,
            "durable_competence": durable_competence,
            "edges": [edge_snap(e) for e in sch.edges.values()],
            "heap": list(sch._heap),
            "seq": sch._seq,
            "sunlight": {
                "bands": sun.bands,
                "prior": sun.canopy_prior,
                "rng": sun.rng.getstate(),
                "gains": vars(sun.gains),
            },
            "medium": None
            if med is None
            else {
                "history": med._history,
                "topics": {k: list(v) for k, v in med._topics.items()},
                "gain": med._gain,
                "pressure": med._pressure,
            },
            "dormant": {
                cid: [edge_snap(e) for e in edges.values()]
                for cid, edges in rt.lifecycle._dormant_edges.items()
            },
        }

    def edges(entries):
        out = {}
        for entry in entries:
            edge = edge_factory(deepcopy(entry))
            if (edge.id, edge.source, edge.target) != (
                entry["id"],
                entry["source"],
                entry["target"],
            ):
                raise Refused("edge factory identity mismatch")
            out[(edge.source, edge.target)] = edge
        return out

    def restore(state):
        if state["durable_competence"] != durable_competence:
            raise Refused("execution competence ownership mismatch")
        cells = {}
        for cid, snap in state["cells"].items():
            if snap["kind"] not in cell_factories:
                raise Refused("unknown trusted cell kind")
            cell = cell_factories[snap["kind"]](cid, deepcopy(snap))
            if cell.id != cid or cell.kind != snap["kind"]:
                raise Refused("cell factory identity mismatch")
            cell.restore(snap)
            cells[cid] = cell
        restored_edges = edges(state["edges"])
        heap = [tuple(v) for v in state["heap"]]
        if (
            {cid for _, _, cid in heap} != set(cells)
            or len(heap) != len(cells)
            or any(key[0] not in cells or key[1] not in cells for key in restored_edges)
        ):
            raise Refused("invalid scheduler deadlines")
        sun = sch.sunlight
        rng = random.Random()
        rng.setstate(_tuples(state["sunlight"]["rng"]))
        med_state = state["medium"]
        medium = None
        if med_state is not None:
            medium = Medium(med_state["history"])
            medium._topics = {
                k: deque((tuple(v) for v in values), maxlen=medium._history)
                for k, values in med_state["topics"].items()
            }
            medium._gain = med_state["gain"]
            medium._pressure = med_state["pressure"]
        dormant = {cid: edges(entries) for cid, entries in state["dormant"].items()}
        sch.cells, sch.edges, sch._heap, sch._seq = cells, restored_edges, heap, state["seq"]
        sch.medium = medium
        sun.rng, sun.bands = rng, state["sunlight"]["bands"]
        sun.canopy_prior = tuple(state["sunlight"]["prior"])
        for k, v in state["sunlight"]["gains"].items():
            setattr(sun.gains, k, v)
        rt.lifecycle._dormant_edges = dormant

    profile.register("clock", 1, clock.snapshot_state, clock.restore_state)
    profile.register("execution", 1, snapshot, restore)
    profile.required_owners.update({"clock", "execution"})


def _tuples(value):
    return tuple(_tuples(v) for v in value) if isinstance(value, list) else value


def register_forest(profile, forest, router=None):
    """Existing neural owners in a declared profile, without minting on restore.

    The environment is a separate owner; trusted setup must register its state.
    Full data attributes preserve counters that model rollback intentionally
    retains. No legacy model restore/rollback semantics are changed.
    """
    from ..ecology.edges import EdgeAdapter

    if (
        forest.store is not profile.store
        or forest.authority is not profile.runtime.authority
        or forest.budgets is not profile.runtime.budgets
        or forest.principal != profile.runtime.principal
        or forest.clock is not profile.runtime.clock
    ):
        raise Refused("forest must share the profile's governance owners")
    from ..ecology.nets import TinyNet

    excluded = {
        "store",
        "authority",
        "budgets",
        "clock",
        "seasons",
        "nets",
        "by_id",
        "edges",
        "gains",
        "_in_index",
        "_edge_dirty",
    }

    def snapshot():
        return _pack(
            {
                "data": {k: v for k, v in vars(forest).items() if k not in excluded},
                "nets": [vars(n) for n in forest.nets],
                "edges": [vars(e) for e in forest.edges.values()],
                "gains": vars(forest.gains),
            }
        )

    def restore(state):
        state = _unpack(state)
        data = state["data"]
        for key in ("budget_id", "measure_bid", "principal"):
            if data[key] != getattr(forest, key):
                raise Refused("forest accounting identity mismatch")
        nets = []
        for attrs in state["nets"]:
            n = TinyNet(attrs["id"], attrs["n_in"], attrs["n_hidden"], 0)
            vars(n).clear()
            vars(n).update(attrs)
            nets.append(n)
        edges = {}
        ids = {n.id for n in nets}
        for attrs in state["edges"]:
            if attrs["source"] not in ids or attrs["target"] not in ids:
                raise Refused("forest edge endpoint missing")
            e = EdgeAdapter(attrs["id"], attrs["source"], attrs["target"])
            vars(e).clear()
            vars(e).update(attrs)
            edges[e.id] = e
        for k in list(vars(forest)):
            if k not in excluded:
                delattr(forest, k)
        vars(forest).update(data)
        forest.nets, forest.by_id, forest.edges = nets, {n.id: n for n in nets}, edges
        vars(forest.gains).clear()
        vars(forest.gains).update(state["gains"])
        forest._in_index, forest._edge_dirty = {}, True

    profile.register("forest", 1, snapshot, restore)
    profile.required_owners.update({"clock", "execution", "forest", "environment"})
    if router is not None:
        profile.register("router", 1, router.snapshot_state, router.restore_state)
    profile.population = (forest, router)


def retire_population(
    profile, forest, router, exchange, cell, *, dorm_token, retire_token, fault=lambda point: None
):
    """One opt-in cross-owner retirement; all paid work must already be settled.

    Tokens retain their existing operation-bound checks. Router reconciliation
    assigns only existing survivors; archives/receipts and budget history remain.
    """
    rt = profile.runtime
    if (
        not {"clock", "execution", "forest", "router"} <= set(profile.owners)
        or profile.population != (forest, router)
        or exchange.rt is not rt
    ):
        raise Refused("retirement requires the complete population profile")

    class World:
        def live(self):
            return list(forest.by_id)

        def err(self, key, cid):
            return forest.regime_probe.get(key, {}).get(cid)

    with profile.metadata_transition("retire:" + cell):
        rt.authority.check(dorm_token, rt.principal, "lifecycle", cell, "dorm-cell")
        rt.authority.check(retire_token, rt.principal, "lifecycle", cell, "retire-cell")
        if any(
            job.get("target") == cell and job.get("status") == "running"
            for job in rt.store.find("governed-job")
        ):
            raise Refused("running attempts must settle before retirement")
        fault("admission")
        neural = forest.by_id.get(cell)
        if neural is None:
            raise Refused("no such neural cell")
        rt.store.put(
            "population-archive",
            cell,
            {
                "id": cell,
                "principal": rt.principal,
                "cycle": forest.cycle,
                "model": _pack(vars(neural)),
                "edges": _pack(
                    [vars(e) for e in forest.edges.values() if e.source == cell or e.target == cell]
                ),
            },
        )
        rt.lifecycle.dorm(cell, dorm_token)
        fault("detach")
        forest.remove_net(cell)
        fault("population")
        router.reconcile(World(), forest.cycle)
        fault("responsibility")
        if exchange._identity(cell) is not None and exchange._identity(cell)["active"]:
            exchange.retire(cell)
        fault("messages")
        rt.lifecycle.retire(cell, retire_token)
        fault("receipt")


def spawn_population(
    profile,
    forest,
    router,
    exchange,
    child,
    parent,
    *,
    token,
    make_cell,
    assignments=(),
    fault=lambda point: None,
):
    """Commit an already prepared child's membership and responsibility move.

    Preparation/training must be paid and qualified separately. This does not
    certify mentorship or a developmental benefit merely because a child exists.
    """
    rt = profile.runtime
    if (
        not {"clock", "execution", "forest", "router"} <= set(profile.owners)
        or profile.population != (forest, router)
        or exchange.rt is not rt
    ):
        raise Refused("spawn requires the complete population profile")

    class World:
        def live(self):
            return list(forest.by_id)

        def err(self, key, cid):
            return forest.regime_probe.get(key, {}).get(cid)

    with profile.metadata_transition("spawn:" + child.id):
        rt.authority.check(token, rt.principal, "lifecycle", child.id, "spawn-cell")
        if parent not in forest.by_id or child.id in forest.by_id:
            raise Refused("spawn requires a live parent and new child")
        if any(
            job.get("target") == parent and job.get("status") == "running"
            for job in rt.store.find("governed-job")
        ):
            raise Refused("parent attempts must settle before responsibility transfer")
        for key in assignments:
            if parent not in router.owners.get(key, []):
                raise Refused("parent does not own the transferred responsibility")
        fault("admission")
        forest.add_net(child, sponsor_id=parent)
        fault("population")
        worker = make_cell(child)
        if worker.id != child.id:
            raise Refused("child execution identity mismatch")
        rt.scheduler.add_cell(worker)
        fault("attachment")
        for key in assignments:
            router.owners[key] = [child.id if cid == parent else cid for cid in router.owners[key]]
        router.reconcile(World(), forest.cycle)
        fault("responsibility")
        exchange.join(child.id)
        fault("messages")
        rt.store.put(
            "lineage",
            child.id,
            {
                "child": child.id,
                "parent": parent,
                "born": forest.cycle,
                "preparation": "caller-qualified",
            },
        )
        rt.store.event(
            "population-spawned", cell=child.id, parent=parent, responsibilities=list(assignments)
        )
        fault("receipt")


def _pack(value):
    """Tagged data encoding keeps infinity/tuple/set distinct without pickle."""
    if value is None or type(value) in (str, int, bool):
        return ["scalar", value]
    if type(value) is float:
        if math.isnan(value):
            raise Refused("NaN owner state is not restorable")
        return ["float", value if math.isfinite(value) else ("+inf" if value > 0 else "-inf")]
    if type(value) is dict:
        return ["dict", [[_pack(k), _pack(v)] for k, v in value.items()]]
    if type(value) in (list, tuple, set):
        values = sorted(value, key=repr) if type(value) is set else value
        return [type(value).__name__, [_pack(v) for v in values]]
    raise Refused("unsupported owner data: " + type(value).__name__)


def _unpack(value):
    kind, body = value
    if kind == "scalar":
        return body
    if kind == "float":
        return float(body) if isinstance(body, str) else body
    if kind == "dict":
        return {_unpack(k): _unpack(v) for k, v in body}
    if kind not in ("list", "tuple", "set"):
        raise Refused("unknown owner data tag")
    return {"list": list, "tuple": tuple, "set": set}[kind](_unpack(v) for v in body)
