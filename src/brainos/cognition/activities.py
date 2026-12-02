"""Rev3 activity records and staged jobs on Runtime's existing Scheduler.

No callbacks, clocks or dispatch run on observation. Handlers are trusted
setup code; observations/arguments are data, never executable code.
"""
from copy import deepcopy
import math
from types import MappingProxyType

from ..kernel.contracts import Refused, digest, encode, quantities
from ..kernel.governance import governed, governed_job, reconcile_job

TERMINAL = frozenset({"completed", "cancelled", "invalidated", "failed", "unknown"})


def _frozen(value):
    if isinstance(value, dict):
        return MappingProxyType({k: _frozen(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_frozen(v) for v in value)
    return value


class Activities:
    def __init__(self, runtime, handlers):
        self.runtime, self.store = runtime, runtime.store
        self.handlers = dict(handlers)
        if any(not isinstance(k, str) or not k or not callable(v)
               for k, v in self.handlers.items()):
            raise Refused("trusted named callable handlers required")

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
            if any(r["id"] == key for r in self.store.find("activity-" + kind)):
                raise Refused("entity id already exists")
            record = dict(id=key, **deepcopy(fields))
            encode(record)
            self._put(kind, record)
            self.store.event("activity-created-" + kind, entity=key)
        return deepcopy(record)

    def intention(self, key, *, purpose, resolution):
        return self._create("intention", key, purpose=purpose, resolution=resolution,
                            status="ready")

    def activity(self, key, intention):
        self._get("intention", intention)
        return self._create("activity", key, intention=intention, status="created",
                            last_dispatch=0, reason=None)

    def bind(self, key, activity, cell, working_state=None):
        a = self._get("activity", activity)
        if a["status"] == "terminal" or cell not in self.runtime.scheduler.cells:
            raise Refused("binding requires an available activity and cell")
        worker = self.runtime.scheduler.cells[cell]
        with self.store.transaction():
            saved = self.store.db.execute(
                "SELECT 1 FROM records WHERE kind='activity-competence' AND id=?", (cell,)).fetchone()
            if saved:
                if digest(worker.params) != self._get("competence", cell)["version"]:
                    raise Refused("uncommitted competence; explicit restart attachment required")
            else:
                self._put("competence", dict(id=cell, params=deepcopy(worker.params),
                                              version=digest(worker.params)))
        return self._create("binding", key, activity=activity, cell=cell,
                            status="ready", working_state=dict(working_state or {}))

    def attach(self, cell):
        """Restore an opted-in worker's durable competence after restart."""
        worker = self.runtime.scheduler.cells[cell]
        worker.params = deepcopy(self._get("competence", cell)["params"])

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
                self._put("competence", dict(id=cell, params=params, version=digest(params)))
                return digest(params)
        return governed(self.store, self.runtime.budgets, self.runtime.authority,
            self.runtime.principal, self.runtime.budget_id, kind="effect", target=cell,
            operation="import-competence", cap=0, do=publish,
            journal=("competence-imported", {"cell": cell, "base_version": expected_version}))

    def submit(self, key, binding, operation, *, args=None, cost=None,
               depends=(), deadline=None):
        if self.store.db.execute("SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (key,)).fetchone():
            raise Refused("job key already has an execution receipt")
        b = self._get("binding", binding)
        a = self._get("activity", b["activity"])
        if a["status"] == "terminal":
            raise Refused("terminal activity cannot accept jobs")
        if deadline is not None and (isinstance(deadline, bool)
                or not isinstance(deadline, (int, float)) or not math.isfinite(deadline)):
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
                self._put("activity", a)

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
            self._put("activity", a)
            self.store.event("activity-transition", activity=activity, action=action)
            self._refresh()

    def ready_jobs(self):
        with self.store.mutex:
            activities = {a["id"]: a for a in self._records("activity")}
            return [dict(j, last_dispatch=activities[j["activity"]]["last_dispatch"])
                    for j in self._records("job") if j["status"] == "ready"
                    and activities[j["activity"]]["status"] == "ready"]

    def execute(self, key):
        with self.store.mutex:
            j = self._get("job", key)
            if j["status"] in TERMINAL:
                return j
            if key not in {r["id"] for r in self.ready_jobs()}:
                raise Refused("job is not ready")
            b = self._get("binding", j["binding"])
            cell = self.runtime.scheduler.cells[b["cell"]]
            params = deepcopy(cell.params)
            version = digest(params)
            context = dict(params=params, version=version,
                           job_id=key,
                           working_state=b["working_state"], args=j["args"],
                           evidence={d: self._get("job", d)["result"]["value"] for d in j["depends"]})

            def compute():
                with self.store.transaction():
                    j["status"] = "running"
                    self._put("job", j)
                    a = self._get("activity", j["activity"])
                    a["status"] = "running"
                    a["last_dispatch"] = self.store.db.execute(
                        "SELECT COALESCE(MAX(seq),0)+1 FROM events").fetchone()[0]
                    self._put("activity", a)
                return self.handlers[j["operation"]](_frozen(context))

            def commit(result):
                if self.runtime.scheduler.cells.get(cell.id) is not cell or digest(cell.params) != version:
                    raise Refused("stale competence or unavailable worker")
                if self._get("activity", j["activity"])["status"] != "running":
                    raise Refused("activity no longer owns promotion")
                if self._get("binding", b["id"])["status"] != "ready":
                    raise Refused("binding invalidated before promotion")
                if not isinstance(result, dict) or "value" not in result:
                    raise Refused("handler must return a staged value")
                if not isinstance(result.get("params", params), dict) or not isinstance(
                        result.get("working_state", b["working_state"]), dict):
                    raise Refused("staged parameters and working state must be dictionaries")
                publish = getattr(self.handlers[j["operation"]], "commit", None)
                if publish is not None:
                    # Trusted registered adapters may publish additional owned
                    # Store state in this same transaction, never external I/O.
                    publish(_frozen(context), result)
                b["working_state"] = deepcopy(result.get("working_state", b["working_state"]))
                self._put("binding", b)
                new_params = deepcopy(result.get("params", params))
                self._put("competence", dict(id=cell.id, params=new_params,
                                              version=digest(new_params)))
                j.update(status="completed", result=result)
                self._put("job", j)
                self._refresh()

            try:
                governed_job(self.runtime, key, target=cell.id, operation=j["operation"],
                             cap=j["cost"], inputs=dict(job=j, version=version),
                             do=compute, commit=commit, deadline=j["deadline"],
                             checkpoint=getattr(self.runtime, "job_checkpoint", None))
                self.attach(cell.id)
            except Exception as exc:
                with self.store.transaction():
                    attempted = self.store.db.execute(
                        "SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (key,)).fetchone()
                    if attempted and self.store.get("governed-job", key)["status"] == "completed":
                        # A post-commit attachment failure cannot rewrite a
                        # committed outcome as a failed/retryable execution.
                        return self._get("job", key)
                    j.update(status="failed" if attempted else "blocked", reason=str(exc))
                    self._put("job", j)
                    self._refresh()
            return self._get("job", key)

    def reconcile(self):
        with self.store.transaction():
            for j in self._records("job"):
                admitted = self.store.db.execute(
                    "SELECT 1 FROM records WHERE kind='governed-job' AND id=?", (j["id"],)).fetchone()
                if admitted and self.store.get("governed-job", j["id"])["status"] == "running":
                    saved = reconcile_job(self.runtime, j["id"],
                                          checkpoint=getattr(self.runtime, "job_checkpoint", None))
                    j.update(status=saved["status"], reason=saved.get("error"))
                    self._put("job", j)
            self._refresh()

    def invalidate_cell(self, cell):
        """Called by the authoritative Scheduler detach transition."""
        with self.store.transaction():
            for binding in self._records("binding"):
                if binding["cell"] == cell:
                    binding["status"] = "invalidated"
                    self._put("binding", binding)
                    self.store.event("activity-binding-invalidated", binding=binding["id"], cell=cell)
            self._refresh()

    def retry_blocked(self, key):
        with self.store.transaction():
            j = self._get("job", key)
            if j["status"] != "blocked":
                raise Refused("only unattempted blocked jobs can be readmitted")
            j.update(status="waiting", reason=None)
            self._put("job", j)
            self._refresh()

    def reclaim(self, activity):
        """Reclaim a terminal frontend graph; durable receipts/journal remain.

        A result still referenced by any other job cannot be reclaimed.
        This is an explicit caller retention choice, never an observer action.
        """
        with self.store.transaction():
            a = self._get("activity", activity)
            jobs = self._records("job")
            owned = {j["id"] for j in jobs if j["activity"] == activity}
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
            return {kind: sorted(self._records(kind), key=lambda r: r["id"])
                    for kind in ("intention", "activity", "binding", "job", "competence")}
