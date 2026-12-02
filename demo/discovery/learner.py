"""Estate adapter for the domain-free source AcquisitionLearner (doc 93)."""
from brainos.cognition.acquisition import AcquisitionLearner as _CoreLearner


class AcquisitionLearner(_CoreLearner):
    def step(self, port):
        acquired = port.perform("search")
        catalogue = acquired["observation"]
        # Demo policy: investigate the least healthy endpoint. Domain-specific
        # target selection stays here; source/action learning lives in src.
        endpoint = min(catalogue["endpoints"], key=lambda e: e["service"])["id"]
        source = self.choose_source(catalogue["sources"])
        cost = acquired["utility_cost"]
        value = None
        if source != self.NO_INFORMATION:
            observed = port.perform("query", endpoint=endpoint, source=source)
            value = observed["observation"]["value"]
            cost += observed["utility_cost"]
        action = self.choose_action(source, value, catalogue["actuators"])
        acted = port.perform("execute", endpoint=endpoint, action=action)
        cost += acted["utility_cost"]
        consequence = acted["observation"]
        reward = self.observe(source, value, action,
                              utility_gain=consequence["improvement"], cost=cost)
        return {"tick": consequence["tick"], "source": source,
                "action": action, "endpoint": endpoint,
                "improvement": consequence["improvement"],
                "service_after": consequence["service_after"],
                "cost": cost, "net_improvement": reward}
