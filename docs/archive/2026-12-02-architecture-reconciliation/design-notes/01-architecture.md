> Historical design note archived 2026-12-02. Read the [current architecture](../../../current/01-architecture.md) first. Original content retained; local links rebased.

# ADNE Architecture (single design)

ADNE is the current architectural approach within the BrainOS
research program (resource-bounded developmental intelligence —
see README). It is not the program's definition: if the ecology
framing fails its gates, the research question survives it.

## Conceptual map (not a software hierarchy)

```text
Authorized purpose            why the organism operates
Motivation & goal formation   what needs to be accomplished
Developmental selection       what should change, and is it worth it
  learning · reasoning* · planning* · communication
  plasticity · exploration        (* candidate, not implemented)
Potentially emergent          specialization · cooperation ·
organization                  hierarchy · reusable capabilities
Trusted substrate             authority · budgets · journal ·
                              execution · conservation
```

Layers describe conceptual roles, not mandatory modules. Nothing
may claim a higher layer's name from a lower layer's mechanism
(see "Primitives, mechanisms, emergence" in
[43-glossary-conventions.md](../../../current/43-glossary-conventions.md)).

## Candidate enabling mechanism families

Recorded as candidates, none prescribed: activation functions,
plasticity (synaptic / homeostatic), exploration policies,
valuation, and regulation (scheduling, oscillatory fields).
A family enters the architecture only via a preregistered
experiment showing it earns its cost (docs 12, 45). Implementing
a member of a family demonstrates a mechanism, never an emergent
phenomenon: dynamic edges are implemented communication, not
emergent cooperation; goal records are implemented artifacts,
not an emergent motivational hierarchy.

## Primitive: developmental cell

```text
h(t+dt) = f_theta(h(t), x(t))      persistent state, trainable params,
y(t)    = g_theta(h(t))            native period dt_i per cell
```

A cell holds a small net, a recurrent controller, a checkpoint, or a
deterministic algorithm behind one runtime protocol. It never blocks
waiting for a global forward pass.

## Trainable edges (EdgeAdapter: the one edge concept)

A connection `i -> j` delivers `m = a*z_i + b`, consumed as
`y_j = f(x) + w*m`. Cells learn (`theta`); the edge learns the
mapping (`a, b`) and the receiver learns the interface (`w`) —
consultation, never imitation. Each edge owns identity, contracts,
versioned checkpoint, metered flops, causal-gate evidence
(true-message vs shuffled-message loss), and lifecycle state
(proposed → active → dormant → retired). Promotion needs the gate
plus an authority permit; density and volume are never evidence.

## Two planes (never merged)

| plane      | carries                        | mechanism                    |
| ---------- | ------------------------------ | ---------------------------- |
| semantic   | typed values, embeddings       | streams + per-edge adapters  |
| regulatory | timing, urgency, gain, feeding | scheduler signals, budgets   |

The semantic plane stays general: predictions, errors, embeddings,
tokens, representations — whatever typed information cells need. The
regulatory plane decides who runs and who gets sunlight. An
oscillatory field may later implement regulation (slice 5) but carries
no semantics.

## Valuation (folded-in economics, not a subsystem)

Pure helpers in `valuation.py`, called by the scheduler and lifecycle:

- `scalar_cost(rates, k)` — declared conversion of a cost vector.
- `marginal_gain(V_with, V_without)` — contribution of a change-set.
- `voi_net(evsi, cost)` — teaching/exploration priced net of transfer.
- `lifecycle_costs(...)` — retain / dormant / prune ordering.
- Allocation by marginal productivity, not precision: rho(a|s) =
  E[dU|s,a] / C(a). Precision feeds the numerator; it is never the
  currency. Precision-proportional scheduling is REJECTED — it
  starves confused cells exactly when compute helps most (see
  03-alternatives.md). Exploration is mandatory (greedy deadlocks
  idle arms, per Taxis M-arm finding), with forced canopy gaps for
  young cells. Stationary bandit guarantees do NOT transfer to the
  nonstationary ecology; Thompson here is a heuristic with
  discounted posteriors, not a theorem.

## Lifecycle (contribution-aware)

Spawn, grow, specialize, dormancy (archive, not delete), retire,
promote validated checkpoints. A cell earns budget by solving,
improving a neighbor, providing redundancy, catching failures others
miss, or preserving rare knowledge. First competent cell never eats
the whole budget: sunlight is capped per cell per period.

## Safety

Kernel owns journal, authority epochs, budgets, mutation, and lifecycle
transitions. Developmental code mints nothing. Safety-critical motor
execution stays outside this tree behind an isolated controller.

## Hypotheses

1. Asynchrony: independently scheduled cells beat lockstep execution
   under latency and contention.
2. Interoperability: independently trained nets compose usefully via
   learned edges.
3. Development: peers improve each other and the topology adapts.
4. Ecology: a developing population beats a static one at matched
   budget.
