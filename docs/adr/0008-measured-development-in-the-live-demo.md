# 0008: The live demo develops and discovers through src

Status: accepted, 2026-12-02

## Context

The live cyber observatory changed its population with demo-only policy:
`demo/devops.py`, `division.py` and `creation.py` decided create / divide /
prune / replace / compete, and `_structure_governor` issued a permit with a
no-op `do`, so the mutation itself happened outside governance. The general
`cognition.development.DevelopmentLoop` and `ecology.organization` (doc 80) and
the doc 99 discovery stack (`cognition.concepts`, `cognition.acquisition`,
`capabilities.primitives`) were tested in harnesses but no live path used them.
"The demo uses src" was therefore only partly true.

## Decision

1. **Measured development is the default.** `ecology.forest_development.
   ForestDevelopment` mirrors the live forest's cells and the router's campaign
   owners into an `Organization`, runs one `DevelopmentLoop` window every 12
   cycles (pressures measured, the cheapest fitting operation trialled
   budget-matched, at most one change kept) and commits kept changes only
   through `structure.spawn_cell` / `retire_cell`. `spawn_cell` registers via
   `Forest.add_net` (one population API). New owners return to the router.
2. **Window compute is metered where it happens.** Mirror cells report every
   real flop increment to a window meter; construction, cloning and rollback
   restore are silent; distillation teacher inference is metered separately.
   The window reserves its share before running and charges what it used
   afterwards; an overrun is charged when the budget allows and otherwise
   recorded as unfunded. Development is its own burn category; the per-cell
   training tally (and the recent-spend HHI) excludes it.
3. **The legacy controllers stay as an explicit comparison arm**
   (`--development legacy`); their tests pin that arm. Router growth now runs
   its mutation inside `governed()`.
4. **Concept discovery runs live** beside the cyber forest: the doc 99
   `DevelopmentalAgent` acts on its Estate through the metered primitive port on
   a dedicated "units" budget in the engine's store. Hidden simulator truth is
   used only by the readout's operator-side ARI check. In-memory history is
   bounded; checkpoints carry agent, world and a short evaluator tail.

Rejected: rewriting `Organization` to own the forest's cells directly. Two
registries of one population would drift; mirroring per window keeps the
forest the single owner and the organization a trial workspace.

## Consequences

- Measured on a copy of the live run: after the metering fix, windows cost
  80k–300k flops, all charged, with none unfunded. Before it, clones and buds
  inherited their parent's lifetime counter and training was counted twice,
  which reported about 1 billion flops "unfunded" and inflated cell training to
  8.5M per cycle.
- Discovery adds about 2 governed operations per cycle (0.07 s/cycle measured
  with 1–2 cells). On the informative source, supplied tasks dominate the
  concepts, so the live ARI there measures retention of a taught rule; doc 100
  remains the evidence for discovery itself.
- Restoring a checkpoint now invalidates the forest's edge index, so restored
  active edges are consulted immediately (previously they stayed invisible
  until some later edge change).
