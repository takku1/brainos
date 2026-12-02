"""Forest adapter for the core responsibility router (doc 90).

The routing logic lives in brainos.ecology.responsibility (domain-
free). This module only exposes a Forest as the router's WORLD:
live cells and per-campaign held-out probe error.
"""
from brainos.ecology.responsibility import     ResponsibilityRouter as _CoreRouter

__all__ = ["ResponsibilityRouter", "ForestWorld"]


class ForestWorld:
    def __init__(self, forest):
        self.forest = forest

    def live(self):
        return [n.id for n in self.forest.nets]

    def err(self, key, cell):
        return self.forest.regime_probe.get(key, {}).get(cell)


class ResponsibilityRouter(_CoreRouter):
    """Same router; call sites pass the Forest."""

    def trainees(self, forest, regime):
        return super().trainees(ForestWorld(forest), regime,
                                cycle=forest.cycle, last_trained=forest.last_trained)

    def observe(self, forest, regime, cycle, trained):
        return super().observe(ForestWorld(forest), regime, cycle, trained)

    def rebalance(self, forest, regimes, cycle):
        return super().rebalance(ForestWorld(forest), regimes, cycle)

    def block(self, forest):
        return super().block(ForestWorld(forest))

    def reconcile(self, forest, cycle):
        # The core calls reconcile(world, ...) internally; wrap only a Forest.
        world = forest if isinstance(forest, ForestWorld) else ForestWorld(forest)
        return super().reconcile(world, cycle)
