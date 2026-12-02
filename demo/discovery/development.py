"""Estate adapter for doc 99 gates D0/D1: one learner, two learning routes.

Supplied tasks (an operator names an endpoint, a source and a taught rule) and
unlabeled inquiries (the learner picks its own endpoint, source and action)
run through the same competence interface: concept lookup in the core
ConceptRefiner, action values in the core AcquisitionLearner, and outcome
credit back into both. Domain-specific target selection stays here.
"""
from brainos.cognition.acquisition import AcquisitionLearner
from brainos.cognition.concepts import ConceptRefiner


class DevelopmentalAgent:
    def __init__(self, seed=1, *, refine_every=25, complexity_cost=0.25,
                 revalue_on_change=True, abstraction=True):
        self.values = AcquisitionLearner(seed=seed)
        self.concepts = ConceptRefiner(complexity_cost=complexity_cost)
        self.refine_every = refine_every
        self.steps = 0
        self.routes = {"task": 0, "inquiry": 0}
        self.changes = []
        self.revalue_on_change = revalue_on_change
        self.abstraction = abstraction

    def _context(self, source, value):
        if source == AcquisitionLearner.NO_INFORMATION:
            return None
        if not self.abstraction:
            return ["raw", value]
        concept = self.concepts.concept_of(source, value)
        return concept if concept is not None else ["new", value]

    def _attempt(self, port, endpoint, source, actuators, route, taught=None):
        cost, value = 0.0, None
        if source != AcquisitionLearner.NO_INFORMATION:
            observed = port.perform("query", endpoint=endpoint, source=source)
            value = observed["observation"]["value"]
            cost += observed["utility_cost"]
        context = self._context(source, value)
        action = (taught.get(str(value)) if taught else None) \
            or self.values.choose_action(source, context, actuators)
        acted = port.perform("execute", endpoint=endpoint, action=action)
        cost += acted["utility_cost"]
        result = acted["observation"]
        self.values.observe(source, context, action,
                            utility_gain=result["improvement"], cost=cost)
        if value is not None:
            self.concepts.record(source, value, action, result["improvement"])
        self.routes[route] += 1
        self.steps += 1
        if self.steps % self.refine_every == 0:
            for change in self.concepts.refine():
                self.changes.append(change)
                if self.revalue_on_change and change["created"]:
                    self.values.forget_source(change["scope"])
        return {"route": route, "tick": result["tick"], "endpoint": endpoint,
                "source": source, "action": action, "cost": cost,
                "improvement": result["improvement"],
                "net": result["improvement"] - cost}

    def inquire(self, port):
        found = port.perform("search")
        catalogue = found["observation"]
        endpoint = min(catalogue["endpoints"], key=lambda e: e["service"])["id"]
        source = self.values.choose_source(catalogue["sources"])
        out = self._attempt(port, endpoint, source, catalogue["actuators"], "inquiry")
        out["cost"] += found["utility_cost"]
        out["net"] -= found["utility_cost"]
        return out

    def perform_task(self, port, task):
        """A supplied task: endpoint and source named, rule taught by an operator.

        The rule maps observed values to actions. It is recorded as a taught
        concept per action and remains subject to held-out revision.
        """
        rule = {str(k): v for k, v in task.get("rule", {}).items()}
        by_action = {}
        for value, action in rule.items():
            by_action.setdefault(action, []).append(int(value))
        for action, values in sorted(by_action.items()):
            known = {self.concepts.concept_of(task["source"], v) for v in values}
            if not any(c and self.concepts.concepts[c]["provenance"] == "taught"
                       for c in known):
                self.concepts.teach(task["source"], values,
                                    evidence={"task": task.get("id"), "action": action})
        return self._attempt(port, task["endpoint"], task["source"],
                             task.get("actuators", ("wait", "allocate", "refresh", "restrict")),
                             "task", taught=rule)

    def snapshot(self):
        return {"version": 1, "values": self.values.snapshot(),
                "concepts": self.concepts.snapshot(), "steps": self.steps,
                "routes": dict(self.routes), "refine_every": self.refine_every,
                "changes": self.changes[-50:],
                "revalue_on_change": self.revalue_on_change,
                "abstraction": self.abstraction}

    @classmethod
    def restore(cls, data):
        if data.get("version") != 1:
            raise ValueError("unsupported agent version")
        agent = cls(refine_every=data["refine_every"],
                    revalue_on_change=data.get("revalue_on_change", True),
                    abstraction=data.get("abstraction", True))
        agent.values = AcquisitionLearner.restore(data["values"])
        agent.concepts = ConceptRefiner.restore(data["concepts"])
        agent.steps = int(data["steps"])
        agent.routes = dict(data["routes"])
        agent.changes = list(data.get("changes", []))
        return agent
