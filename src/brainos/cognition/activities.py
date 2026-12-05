"""Rev3 activity records and staged jobs on Runtime's existing Scheduler.

No callbacks, clocks or dispatch run on observation. Handlers are trusted
setup code; observations/arguments are data, never executable code.
"""
from copy import deepcopy
from functools import wraps
from types import MappingProxyType

from ..kernel.contracts import Refused, digest, encode, finite_number, quantities
from ..kernel.governance import governed, governed_job, reconcile_job
from .objectives import ObjectiveRecords

TERMINAL = frozenset({"completed", "cancelled", "invalidated", "failed", "unknown"})


def _profile_mutation(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.store.mutex:
            self._profile_guard()
            return method(self, *args, **kwargs)
    return call


def _frozen(value):
    if isinstance(value, dict):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_frozen(v) for v in value)
    return value



def competence_version(worker):
    """ADR 0021 S2: a worker whose competence has an owner (a Forest net)
    reports that owner's version, which moves exactly when its weights or
    availability change. Descriptor params are then display only. Other
    workers keep the params digest."""
    owned = getattr(worker, "competence_version", None)
    return owned() if callable(owned) else digest(worker.params)


def _owner_held(worker):
    return callable(getattr(worker, "competence_version", None))

class Activities(ObjectiveRecords):
    def __init__(self, runtime, handlers, *, concurrent=False, workers=4,
                 cell_capacity=1, read_only=()):
        self.runtime, self.store = runtime, runtime.store
        self.handlers = dict(handlers)
        if any(not isinstance(k, str) or not k or not callable(v)
               for k, v in self.handlers.items()):
            raise Refused("trusted named callable handlers required")
        if type(concurrent) is not bool or type(workers) is not int or not 1 <= workers <= 32:
            raise Refused("bounded explicit activity execution profile required")
        if isinstance(cell_capacity, dict):
            if (len(cell_capacity) > 128 or any(not isinstance(k, str) or not k or len(k) > 256
                                               for k in cell_capacity)):
                raise Refused("bounded per-cell capacity map required")
            capacities = cell_capacity.values()
        else:
            capacities = [cell_capacity]
        if any(type(n) is not int or not 1 <= n <= 32 for n in capacities):
            raise Refused("cell capacity must be an integer in [1,32]")
        if not isinstance(read_only, (list, tuple, set, frozenset)):
            raise Refused("trusted read-only operation collection required")
        read_only = list(read_only)
        if any(not isinstance(k, str) or not k or len(k) > 256 for k in read_only):
            raise Refused("trusted read-only operation names required")
        self._concurrent = concurrent
        self._profile_id = digest([runtime.principal, runtime.budget_id])
        self._config = dict(id=self._profile_id, schema=1, principal=runtime.principal,
                            budget=runtime.budget_id, concurrent=True, workers=workers,
                            cell_capacity=deepcopy(cell_capacity), read_only=sorted(set(read_only)))
        with self.store.mutex:
            existing = self.store.db.execute("SELECT 1 FROM records WHERE kind=? AND id=?",
                ("activity-execution-profile", self._profile_id)).fetchone()
            if existing:
                if not concurrent or encode(self.store.get("activity-execution-profile", self._profile_id)) != encode(self._config):
                    raise Refused("activity execution profile differs from durable owner")
            elif concurrent:
                if any(j["status"] not in TERMINAL for j in self._records("job")):
                    raise Refused("unresolved legacy jobs prevent profile activation")
                attached = getattr(runtime.scheduler, "activities", None)
                if attached is not None and not attached.concurrent:
                    raise Refused("activate a new execution profile at a quiescent restart")
                with self.store.transaction():
                    self.store.put("activity-execution-profile", self._profile_id, self._config)
                    self.store.event("activity-execution-profile", profile=self._profile_id,
                                     workers=workers, cell_capacity=cell_capacity)
            if concurrent and not hasattr(self.store, "_activity_leases"):
                self.store._activity_leases = {}

    @property
    def concurrent(self):
        return self._concurrent

    @property
    def workers(self):
        return self._config["workers"]

    def _profile_guard(self):
        saved = self.store.read_one("SELECT 1 FROM records WHERE kind=? AND id=?",
            ("activity-execution-profile", self._profile_id))
        if self.concurrent:
            if not saved or encode(self.store.get("activity-execution-profile", self._profile_id)) != encode(self._config):
                raise Refused("activity execution profile changed")
        elif saved:
            raise Refused("legacy owner cannot bypass the concurrent execution profile")

    def _capacity(self, cell):
        value = self._config["cell_capacity"]
        return value.get(cell, 1) if isinstance(value, dict) else value

    def cell_busy(self, cell):
        with self.store.mutex:
            return any(r["cell"] == cell for r in getattr(self.store, "_activity_leases", {}).values())

    def fit_jobs(self, ordered, limit):
        """Capacity filter only; priority remains owned by Scheduler."""
        with self.store.mutex:
            self._profile_guard()
            leases = list(self.store._activity_leases.values())
            out = []
            for job in ordered:
                binding = self._get("binding", job["binding"])
                cell = binding["cell"]
                capacity = self._capacity(cell)
                units = 1 if job["operation"] in self._config["read_only"] else capacity
                if (any(r["binding"] == binding["id"] or r["job"] == job["id"] for r in leases)
                        or sum(r["units"] for r in leases if r["cell"] == cell) + units > capacity):
                    continue
                out.append(job)
                leases.append(dict(cell=cell, binding=binding["id"], job=job["id"], units=units))
                if len(out) == limit:
                    break
            return out

    def _get(self, kind, key):
        record = self.store.get("activity-" + kind, key)
        if record["principal"] != self.runtime.principal or record["budget"] != self.runtime.budget_id:
            raise Refused("activity record scope mismatch")
        return record

    def _records(self, kind):
        return [r for r in self.store.find("activity-" + kind)
                if r["principal"] == self.runtime.principal
                and r["budget"] == self.runtime.budget_id]

    def _put(self, kind, record):
        record.update(principal=self.runtime.principal, budget=self.runtime.budget_id)
        self.store.put("activity-" + kind, record["id"], record)

    def _create(self, kind, key, **fields):
        if not isinstance(key, str) or not key:
            raise Refused("nonempty entity id required")
        with self.store.transaction():
            self._profile_guard()
            if any(r["id"] == key for r in self.store.find("activity-" + kind)):
                raise Refused("entity id already exists")
            record = dict(id=key, **deepcopy(fields))
            encode(record)
            self._put(kind, record)
            self.store.event("activity-created-" + kind, entity=key)
        return deepcopy(record)

    def intention(self, key, *, purpose, resolution, objective=None, objective_revision=None):
        if objective is not None:
            with self.store.transaction():
                goal = self.objective_ready(objective, objective_revision)
                if goal['purpose'] != purpose:
                    raise Refused('intention objective purpose mismatch')
                return self._create('intention', key, purpose=purpose, resolution=resolution,
                    status='ready', objective=objective, objective_revision=objective_revision)
        if objective_revision is not None:
            raise Refused('objective revision requires an objective')
        return self._create("intention", key, purpose=purpose, resolution=resolution,
                            status="ready")

    def activity(self, key, intention):
        self._intention_objective_guard(intention)
        extra = {"generation": 0} if self.concurrent else {}
        return self._create("activity", key, intention=intention, status="created",
                            last_dispatch=0, reason=None, **extra)

    @_profile_mutation
    def bind(self, key, activity, cell, working_state=None):
        a = self._get("activity", activity)
        if a["status"] == "terminal" or cell not in self.runtime.scheduler.cells:
            raise Refused("binding requires an available activity and cell")
        worker = self.runtime.scheduler.cells[cell]
        with self.store.transaction():
            saved = self.store.db.execute(
                "SELECT 1 FROM records WHERE kind='activity-competence' AND id=?", (cell,)).fetchone()
            if saved:
                if competence_version(worker) != self._get("competence", cell)["version"]:
                    raise Refused("uncommitted competence; explicit restart attachment required")
            else:
                self._put("competence", dict(id=cell, params=deepcopy(worker.params),
                                              version=competence_version(worker)))
        return self._create("binding", key, activity=activity, cell=cell,
                            status="ready", working_state=dict(working_state or {}))

    @_profile_mutation
    def attach(self, cell):
        """Restore an opted-in worker's durable competence after restart."""
        worker = self.runtime.scheduler.cells[cell]
        if _owner_held(worker):
            # The owner restores weights and version together; a mismatch
            # means different weights, never something to relabel.
            if competence_version(worker) != self._get("competence", cell)["version"]:
                raise Refused("owner competence differs from the committed version")
            return
        worker.params = deepcopy(self._get("competence", cell)["params"])

    @_profile_mutation
    def import_competence(self, cell, expected_version):
        """Trusted bridge publishes an externally updated Cell artifact.

        No Cell parameters are overwritten. A running/pending binding prevents
        this import; the caller must reconcile its jobs first. New code should
        normally use staged job updates, not this legacy-integration boundary.
        """
        def publish():
            with self.store.transaction():
                worker = self.runtime.scheduler.cells.get(cell)
                if worker is None or self._get("competence", cell)["version"] != expected_version:
                    raise Refused("stale external competence publication")
                bindings = {b["id"] for b in self._records("binding") if b["cell"] == cell}
                if any(j["binding"] in bindings and j["status"] not in TERMINAL
                       for j in self._records("job")):
                    raise Refused("active bindings prevent external competence publication")
                params = deepcopy(worker.params)
                version = competence_version(worker)
                self._put("competence", dict(id=cell, params=params, version=version))
                return version
        return governed(self.store, self.runtime.budgets, self.runtime.authority,
            self.runtime.principal, self.runtime.budget_id, kind="effect", target=cell,
            operation="import-competence", cap=0, do=publish,
            journal=("competence-imported", {"cell": cell, "base_version": expected_version}))

    def submit(self, key, binding, operation, *, args=None, cost=None,
               depends=(), deadline=None):
        if self.store.read_one("SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (key,)):
            raise Refused("job key already has an execution receipt")
        b = self._get("binding", binding)
        a = self._get("activity", b["activity"])
        self._intention_objective_guard(a['intention'])
        if a["status"] == "terminal":
            raise Refused("terminal activity cannot accept jobs")
        if deadline is not None and not finite_number(deadline):
            raise Refused("finite deadline required")
        if operation not in self.handlers:
            raise Refused("unregistered job operation")
        depends = list(dict.fromkeys(depends))
        for dep in depends:
            self._get("job", dep)  # existing-only edges make the dependency graph acyclic
        cost = quantities(cost)
        with self.store.transaction():
            order = self.store.db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM events").fetchone()[0]
            j = self._create("job", key, binding=binding, activity=b["activity"],
                             operation=operation, args=dict(args or {}), cost=cost,
                             depends=depends, deadline=deadline, order=order,
                             status="waiting", result=None, reason=None)
            self._refresh()
        return self._get("job", j["id"])

    def _refresh(self):
        jobs = self._records("job")
        by_id = {j["id"]: j for j in jobs}
        activities = {a["id"]: a for a in self._records("activity")}
        changed = True
        while changed:
            changed = False
            for j in jobs:
                if j["status"] in TERMINAL or j["status"] == "running":
                    continue
                b = self._get("binding", j["binding"])
                a = activities[j["activity"]]
                try:
                    self._intention_objective_guard(a['intention'])
                except Refused:
                    j.update(status='invalidated', reason='objective-stale-or-blocked')
                    self._put('job', j)
                    changed = True
                    continue
                if (a["status"] == "terminal" or b["status"] != "ready"
                        or b["cell"] not in self.runtime.scheduler.cells):
                    status, reason = "invalidated", "participant-unavailable"
                elif any(by_id[d]["status"] in TERMINAL - {"completed"} for d in j["depends"]):
                    status, reason = "invalidated", "dependency-invalidated"
                elif j["status"] == "blocked":
                    continue
                else:
                    status = "ready" if all(by_id[d]["status"] == "completed"
                                            for d in j["depends"]) else "waiting"
                    reason = None
                if status != j["status"]:
                    j.update(status=status, reason=reason)
                    self._put("job", j)
                    changed = True
        for a in activities.values():
            if a["status"] in ("terminal", "suspended"):
                continue
            owned = [j for j in jobs if j["activity"] == a["id"]]
            if owned:
                if all(j["status"] in TERMINAL for j in owned):
                    a.update(status="terminal", reason="completed" if all(
                        j["status"] == "completed" for j in owned) else "attempt-failed")
                else:
                    a["status"] = "ready" if any(j["status"] == "ready" for j in owned) else "waiting"
                    if self.concurrent and any(j["status"] == "running" for j in owned):
                        a["status"] = "running"
                self._put("activity", a)

    @_profile_mutation
    def transition(self, activity, action):
        with self.store.transaction():
            a = self._get("activity", activity)
            if a["status"] == "terminal":
                raise Refused("activity already terminal")
            if action == "cancel":
                a.update(status="terminal", reason="cancelled")
                for j in self._records("job"):
                    if j["activity"] == activity and j["status"] not in TERMINAL:
                        if j["status"] == "running":
                            raise Refused("running job must settle before cancellation")
                        j.update(status="cancelled", reason="activity-cancelled")
                        self._put("job", j)
            elif action == "suspend":
                a["status"] = "suspended"
            elif action == "resume" and a["status"] == "suspended":
                a["status"] = "created"
            else:
                raise Refused("invalid activity transition")
            if self.concurrent:
                a["generation"] = a.get("generation", 0) + 1
            self._put("activity", a)
            self.store.event("activity-transition", activity=activity, action=action)
            self._refresh()

    def ready_jobs(self):
        with self.store.mutex:
            activities = {a["id"]: a for a in self._records("activity")}
            return [dict(j, last_dispatch=activities[j["activity"]]["last_dispatch"])
                    for j in self._records("job") if j["status"] == "ready"
                    and activities[j["activity"]]["status"] in (
                        {"ready", "running"} if self.concurrent else {"ready"})]

    def execute(self, key):
        if not self.concurrent:
            with self.store.mutex:
                self._profile_guard()
                return self._execute_staged(key)
        with self.store.mutex:
            self._profile_guard()
            job = self._get("job", key)
            if job["status"] in TERMINAL or job["status"] == "running":
                return job
            binding = self._get("binding", job["binding"])
            cell = binding["cell"]
            leases = self.store._activity_leases
            capacity = self._capacity(cell)
            units = 1 if job["operation"] in self._config["read_only"] else capacity
            if (any(r["job"] == key or r["binding"] == binding["id"] for r in leases.values())
                    or sum(r["units"] for r in leases.values() if r["cell"] == cell) + units > capacity):
                return dict(job, reason="cell-capacity")
            existing = self.store.db.execute("SELECT 1 FROM records WHERE kind=? AND id=?",
                                              ("governed-job", key)).fetchone()
            if existing and self.store.get("governed-job", key)["status"] == "running":
                return dict(job, status="running", reason="unresolved admitted attempt")
            token = object()
            leases[key] = dict(job=key, binding=binding["id"], cell=cell, units=units, token=token)
        try:
            return self._execute_staged(key)
        finally:
            with self.store.mutex:
                if leases.get(key, {}).get("token") is token:
                    del leases[key]

    def _execute_staged(self, key):
        with self.store.mutex:
            j = self._get("job", key)
            if j["status"] in TERMINAL:
                return j
            if key not in {r["id"] for r in self.ready_jobs()}:
                if self.concurrent:
                    return dict(j, reason="not-ready")
                raise Refused("job is not ready")
            b = self._get("binding", j["binding"])
            self._intention_objective_guard(self._get('activity', j['activity'])['intention'])
            cell = self.runtime.scheduler.cells[b["cell"]]
            params = deepcopy(cell.params)
            version = competence_version(cell)
            context = dict(params=params, version=version,
                           job_id=key,
                           working_state=b["working_state"], args=j["args"],
                           evidence={d: self._get("job", d)["result"]["value"] for d in j["depends"]})
            handler = self.handlers.get(j["operation"])
            generation = self._get("activity", j["activity"]).get("generation", 0)

        def scope():
            self._profile_guard()
            current = self._get("activity", j["activity"])
            self._intention_objective_guard(current['intention'])
            current_binding = self._get("binding", b["id"])
            if (self.runtime.scheduler.cells.get(cell.id) is not cell
                    or competence_version(cell) != version
                    or self._get("competence", cell.id)["version"] != version):
                raise Refused("stale or uncommitted competence")
            if (current["status"] in {"terminal", "suspended"}
                    or current.get("generation", 0) != generation
                    or self._get("job", key)["status"] in TERMINAL):
                raise Refused("activity generation no longer owns execution")
            if (current_binding["status"] != "ready"
                    or digest(current_binding["working_state"]) != digest(b["working_state"])):
                raise Refused("binding changed before promotion")
            if handler is None or self.handlers.get(j["operation"]) is not handler:
                raise Refused("registered handler changed")

        def compute():
            with self.store.transaction():
                if self.concurrent:
                    scope()
                j["status"] = "running"
                self._put("job", j)
                a = self._get("activity", j["activity"])
                a["status"] = "running"
                a["last_dispatch"] = self.store.db.execute(
                    "SELECT COALESCE(MAX(seq),0)+1 FROM events").fetchone()[0]
                self._put("activity", a)
            return (handler if self.concurrent else self.handlers[j["operation"]])(_frozen(context))

        def commit(result):
            self._intention_objective_guard(self._get('activity', j['activity'])['intention'])
            if self.concurrent:
                scope()
            if (self.runtime.scheduler.cells.get(cell.id) is not cell
                    or competence_version(cell) != version):
                raise Refused("stale competence or unavailable worker")
            if not self.concurrent and self._get("activity", j["activity"])["status"] != "running":
                raise Refused("activity no longer owns promotion")
            if self._get("binding", b["id"])["status"] != "ready":
                raise Refused("binding invalidated before promotion")
            if not isinstance(result, dict) or "value" not in result:
                raise Refused("handler must return a staged value")
            if not isinstance(result.get("params", params), dict) or not isinstance(
                    result.get("working_state", b["working_state"]), dict):
                raise Refused("staged parameters and working state must be dictionaries")
            if (self.concurrent and j["operation"] in self._config["read_only"]
                    and digest(result.get("params", params)) != digest(params)):
                raise Refused("read-only handler cannot change competence")
            publish = getattr(handler if self.concurrent else self.handlers[j["operation"]], "commit", None)
            if publish is not None:
                # Trusted registered adapters may publish additional owned
                # Store state in this same transaction, never external I/O.
                publish(_frozen(context), result)
            b["working_state"] = deepcopy(result.get("working_state", b["working_state"]))
            self._put("binding", b)
            new_params = deepcopy(result.get("params", params))
            if _owner_held(cell):
                if digest(new_params) != digest(params):
                    raise Refused("owner-held competence changes only through its owner")
                new_version = version
            else:
                new_version = digest(new_params)
            self._put("competence", dict(id=cell.id, params=new_params,
                                          version=new_version))
            j.update(status="completed", result=result)
            self._put("job", j)
            self._refresh()

        try:
            governed_job(self.runtime, key, target=cell.id, operation=j["operation"],
                         cap=j["cost"], inputs=dict(job=j, version=version),
                         do=compute, commit=commit, deadline=j["deadline"],
                         checkpoint=getattr(self.runtime, "job_checkpoint", None),
                         check=scope if self.concurrent else None)
            with self.store.mutex:
                self.attach(cell.id)
        except Exception as exc:
            with self.store.transaction():
                attempted = self.store.db.execute(
                    "SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (key,)).fetchone()
                if attempted and self.store.get("governed-job", key)["status"] == "completed":
                    # A post-commit attachment failure cannot rewrite a
                    # committed outcome as a failed/retryable execution.
                    return self._get("job", key)
                if attempted and self.store.get("governed-job", key)["status"] == "unknown":
                    current = self._get("job", key)
                    if current["status"] not in TERMINAL:
                        current.update(status="unknown", reason="governed attempt was fenced")
                        self._put("job", current)
                        self._refresh()
                    return current
                if self.concurrent and self._get("job", key)["status"] in TERMINAL:
                    return self._get("job", key)
                j.update(status="failed" if attempted else "blocked", reason=str(exc))
                self._put("job", j)
                self._refresh()
        with self.store.mutex:
            return self._get("job", key)

    def reconcile(self, *, fence_active=False):
        with self.store.transaction():
            self._profile_guard()
            for j in self._records("job"):
                admitted = self.store.db.execute(
                    "SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (j["id"],)).fetchone()
                if not admitted:
                    continue
                saved = self.store.get("governed-job", j["id"])
                if saved["status"] == "running":
                    if (self.concurrent and not fence_active
                            and j["id"] in self.store._activity_leases):
                        continue
                    saved = reconcile_job(self.runtime, j["id"],
                        checkpoint=getattr(self.runtime, "job_checkpoint", None))
                if saved["status"] in {"failed", "unknown"} and j["status"] not in TERMINAL:
                    j.update(status=saved["status"], reason=saved.get("error"))
                    self._put("job", j)
                if saved["status"] == "completed" and j["status"] not in TERMINAL:
                    raise Refused("completed governed receipt is missing its atomic frontend promotion")
            self._refresh()
        if self.concurrent:
            # Trusted adapters recover their own linked sub-operations after
            # frontend settlement. Run outside the Store transaction: recovery
            # hooks must not hold it while waiting on another capability.
            seen = set()
            for handler in tuple(self.handlers.values()):
                if id(handler) in seen:
                    continue
                seen.add(id(handler))
                recover = getattr(handler, "reconcile", None)
                if recover is not None:
                    recover()

    @_profile_mutation
    def invalidate_cell(self, cell):
        """Called by the authoritative Scheduler detach transition."""
        with self.store.transaction():
            for binding in self._records("binding"):
                if binding["cell"] == cell:
                    binding["status"] = "invalidated"
                    self._put("binding", binding)
                    self.store.event("activity-binding-invalidated", binding=binding["id"], cell=cell)
            self._refresh()

    @_profile_mutation
    def retry_blocked(self, key):
        with self.store.transaction():
            j = self._get("job", key)
            if j["status"] != "blocked":
                raise Refused("only unattempted blocked jobs can be readmitted")
            j.update(status="waiting", reason=None)
            self._put("job", j)
            self._refresh()

    @_profile_mutation
    def reclaim(self, activity):
        """Reclaim a terminal frontend graph; durable receipts/journal remain.

        A result still referenced by any other job cannot be reclaimed.
        This is an explicit caller retention choice, never an observer action.
        """
        with self.store.transaction():
            a = self._get("activity", activity)
            jobs = self._records("job")
            owned = {j["id"] for j in jobs if j["activity"] == activity}
            if self.concurrent and any(key in self.store._activity_leases for key in owned):
                raise Refused("activity still owns executing leases")
            if a["status"] != "terminal" or any(j["status"] not in TERMINAL
                    for j in jobs if j["id"] in owned):
                raise Refused("only terminal activities can be reclaimed")
            if any(owned.intersection(j["depends"]) for j in jobs if j["id"] not in owned):
                raise Refused("activity results still have consumers")
            for key in owned:
                self.store.delete("activity-job", key)
            for b in self._records("binding"):
                if b["activity"] == activity:
                    self.store.delete("activity-binding", b["id"])
            self.store.delete("activity-activity", activity)
            self.store.event("activity-reclaimed", activity=activity, jobs=sorted(owned))

    def snapshot(self):
        with self.store.mutex:
            result = {kind: sorted(self._records(kind), key=lambda r: r["id"])
                      for kind in ("intention", "activity", "binding", "job", "competence")}
            if self.concurrent:
                result["execution_profile"] = self._records("execution-profile")
            return result
