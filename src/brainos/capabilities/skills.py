"""Versioned executable skills (Rev2 Section 09).

A SkillSpec is a contract: initiation, policy, termination, cost,
authority, validation, rollback. Bare language descriptions are
hypotheses until validation passes — they are never skills.
"""

from ..kernel.contracts import Refused

__all__ = ["SkillSpec", "SkillRegistry"]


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
        self._skills = {}

    def register(self, spec, *, tested=False):
        spec = spec if isinstance(spec, SkillSpec) else SkillSpec(spec)
        if not tested:
            raise Refused("untested code is not a skill")
        key = (spec["name"], spec["version"])
        self._skills[key] = spec
        with self.store.transaction():
            self.store.put("skill", "%s@%s" % key, dict(spec))
        return spec

    def get(self, name, version=None):
        if version is not None:
            return self._skills.get((name, version))
        cands = [s for (n, _), s in self._skills.items() if n == name]
        if not cands:
            return None
        return sorted(cands, key=lambda s: s["version"])[-1]
