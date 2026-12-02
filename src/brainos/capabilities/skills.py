"""Versioned executable skills (Rev2 Section 09).

A SkillSpec is a contract: initiation, policy, termination, cost,
authority, validation, rollback. Bare language descriptions are
hypotheses until validation passes — they are never skills.
"""

from copy import deepcopy
from ..kernel.contracts import Refused, quantities
from ..kernel.governance import governed

__all__ = ["SkillSpec", "SkillRegistry", "SkillExecutor"]


class SkillSpec(dict):
    REQUIRED = ("name", "version", "initiation", "policy",
                "termination", "cost", "authority", "validation",
                "rollback")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.REQUIRED:
            if field not in self:
                raise Refused("skill missing %s" % field)


class SkillRegistry:
    """Versioned, tested skill library. Only validated skills answer."""

    def __init__(self, store):
        self.store = store
        self._skills = {(r["name"], r["version"]): SkillSpec(r)
                        for r in store.find("skill")}

    def register(self, spec, *, tested=False):
        spec = deepcopy(spec if isinstance(spec, SkillSpec) else SkillSpec(spec))
        if not tested:
            raise Refused("untested code is not a skill")
        key = (spec["name"], spec["version"])
        with self.store.transaction():
            self.store.put("skill", "%s@%s" % key, dict(spec))
        self._skills[key] = spec
        return deepcopy(spec)

    def get(self, name, version=None):
        if version is not None:
            return deepcopy(self._skills.get((name, version)))
        cands = [s for (n, _), s in self._skills.items() if n == name]
        if not cands:
            return None
        return deepcopy(sorted(cands, key=lambda s: s["version"])[-1])


class SkillExecutor:
    """Resolve trusted named contracts and execute through the kernel once.

    Specs remain JSON metadata. Operator setup supplies callbacks; neither
    model text nor stored descriptions can load code or authorize a connector.
    External-effect recovery still requires provider reconciliation.
    """
    def __init__(self, registry, store, budgets, authority, principal, budget_id, bindings):
        self.registry, self.store, self.budgets = registry, store, budgets
        self.authority, self.principal, self.budget_id = authority, principal, budget_id
        self.bindings = dict(bindings)

    def execute(self, name, context, version=None):
        spec = self.registry.get(name, version)
        if spec is None:
            raise Refused("no validated skill version")
        callbacks = {}
        for field in ("initiation", "policy", "termination", "validation", "rollback"):
            fn = self.bindings.get(spec[field])
            if not callable(fn):
                raise Refused("unbound skill contract: " + field)
            callbacks[field] = fn
        context = deepcopy(context)
        scope = spec["authority"]
        if not isinstance(scope, dict) or set(scope) != {"kind", "target", "operation"}:
            raise Refused("executable skill requires an explicit authority scope")
        cap = quantities(spec["cost"])
        if not callbacks["initiation"](context):
            raise Refused("skill initiation refused")

        def perform():
            result = None
            try:
                result = callbacks["policy"](context)
                if not callbacks["termination"](context, result):
                    raise Refused("skill termination criterion failed")
                if not callbacks["validation"](context, result):
                    raise Refused("skill result validation failed")
                return result
            except Exception:
                callbacks["rollback"](context, result)
                raise

        return governed(self.store, self.budgets, self.authority,
                        self.principal, self.budget_id, **scope, cap=cap,
                        fail_cost=cap, do=perform,
                        journal=("skill-executed", {"skill": spec["name"],
                                                     "version": spec["version"]}))
