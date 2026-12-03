# 138 Distributed compositional integration (protocol)

Date: 2026-12-03. Status: **protocol, not yet run**. Follows
[136](136-emergent-shared-layer.md) and [137](137-harmonic-coupling.md)
after an owner-supplied review of 129, 135, 136 and 137.

## Why a new experiment

136 showed collective information availability: a decoder with access to
every cell recovers the world (0.99) that no cell has (0.75). But that
decoder is an outside observer, and untrained cells did as well, so the
result came from complementary sensors, not cognitive organization. 137
is a consensus estimator whose exchange is scheduled by oscillation; even
a positive result would show better distributed filtering, not
integration. Agreement is not the quantity to optimize.

The question here is narrower and harder: **can a population of
specialized cells answer questions none of them can answer alone, with
the answer computed by the population's own messages rather than by an
external decoder, and does oscillatory timing add anything over an
equally capable non-oscillatory scheduler?**

## Model

Working name: adaptive distributed representational dynamics (a
synthesis, not an established theory). Each cell i keeps a private state
z_i of its own width, trained on its own observations o_i. Messages are
translated into the recipient's space by a learned map T_ji (Plato's-key
rotation or ridge, `ecology/latent.py`), and assimilated by a
recipient-specific learned function B_ji, not by averaging:

    z_i <- f_i(z_i, o_i) + sum_j g_ji(t) B_ji(z_i, T_ji(z_j))

The gate g_ji = q_ji * phase_ji separates what is sent (T, B), whether
it is useful (q_ji, learned from the marginal value of the message), and
when it is sent (phase_ji, optional). Message value:
V_ji = E[L_i without m - L_i with m | context] - lambda * cost(m).
The oscillator never decides meaning or truth.

## World and tasks

Hidden factors are split across cells: each cell observes a different
subset of factors (no overlap needed for a question). Queries arrive at
one asker cell and require combining factors held by 2-3 other cells,
including conjunctive relations (the doc 126 failure case), temporal
dependence (factors observed at different times) and held-out factor
combinations never seen together in training. The asker must answer
from its own readout after messaging. No component sees all cells.

## Arms (matched observations, message count, compute ceiling)

| Arm | Mechanism |
| --- | --- |
| A | Independent specialized cells, no communication (floor) |
| B | Central concatenation / PCA decoder (observer reference, not a candidate) |
| C | Consensus communication (averaging, as in 137) |
| D | Learned translation T_ji with learned assimilation B_ji, always on |
| E | D plus task-conditioned adaptive gating q_ji (event-driven) |
| F | E plus oscillatory timing, at the same message count as E |

Costs are matched in messages sent and in declared compute per step, not
only in total exchange weight.

## Measurements and predictions

- **Collective competence:** D, E and F beat A on composed queries and
  approach B. Failure: no communicating arm beats A by more than the
  bootstrap interval.
- **Not consensus:** D/E beat C on composed queries; C erodes specialist
  accuracy on single-factor queries.
- **Causal integration:** cutting the learned links that E relies on for a
  query type drops that query type's accuracy, and cutting unrelated links
  does not (selective lesion).
- **Functional differentiation:** each cell's single-factor accuracy in D-F
  stays within a stated margin of A.
- **Temporal coordination:** F beats E at equal message count. If not,
  oscillation stays out of the architecture.
- **Cumulative development:** after learning query family 1, family 2
  (sharing some links) is learned with fewer samples than from scratch.

Seeds, margins and sample counts are fixed in the fixture header before
the first confirmatory run; engineering seeds are reported separately.

## Objective and information measurement (added before any 138 run)

Four kinds of coordination are kept apart: synchronization (timing),
consensus (agreement), information integration (combining complementary
information) and functional composition (a capability produced by
coordinated computation). The target is the last two; consensus is not
required and synchrony is only a candidate means.

No arm is rewarded for synchrony or synergy directly. The design objective
is J = E[collective utility] - lambda * total cost, and each component is
reported separately: collective task performance, preserved individual
competence, synergistic information, messages and compute.

Synergy is measured with partial information decomposition (PID,
Williams & Beer 2010): I(Y; Z1, Z2) = R + U1 + U2 + S. No decomposition is
universally accepted for high-dimensional continuous variables, so
composed queries use low-cardinality discrete factors and answers, and S
is computed exactly with the BROJA decomposition (Bertschinger et al.
2014) on those discrete variables, with I_min (Williams & Beer) reported
beside it as a robustness check. A pure-synergy query (XOR of factors held
by different cells) and a pure-redundancy query (the same factor seen by
two cells) serve as known-answer instrument checks before any arm is
scored. Each cell's readout is discretized the same way, so the
decomposition is applied to what the cells actually compute, not to an
external decoder's view.

## Requirements after the 136/137 negative results (added before any 138 run)

136 and 137 reject two operationalizations of the harmonic layer
(consensus representation; phase-gated distributed estimation). They are
kept as baselines and not retuned. They do not show that temporal
coordination is useless for distributed computation; the envisioned
dynamic (cells form a temporary coalition around a problem, solve it,
retain what was learned, dissolve) remains untested.

**Local usefulness is not collective usefulness.** 137's learned coupling
optimized the right thing for its objective (peers that explain my data)
and produced isolated communities. Message value here is measured against
an independently evaluated activity outcome:
V(j->i, m | a) = E[U_a | do(m)] - E[U_a | do(nothing)] - lambda * C(m),
estimated by paired intervention (the same episode with and without the
message). A message that does nothing for the recipient's own model but
completes a collective task is valuable.

**Levels of collective intelligence**, each reported separately:
1. distributed information (shown in 136);
2. collective inference: answering what no cell can, through exchanges;
3. emergent coordination: cells discover whom to consult, when and why;
4. collective learning: interactions leave reusable competence;
5. developmental organization: the population reorganizes around it.
138 targets level 2 and tests 3-4; level 2 alone is ordinary distributed
computation. The distinctions measured: information available to an
external observer; information actually exchanged; inference performed
through exchanges; autonomous discovery of useful relationships; retained
improvement in later collective performance.

**Controls:** independent cells; communication ablation (per link and per
query type); ordinary structured messaging (fixed routing to the cells
that hold the factors); centralized composition; a strong non-oscillatory
adaptive communicator. Oscillatory coordination is optional and must beat
that adaptive communicator at equal cost before adoption.

**Costs counted:** messages, transmitted dimensions/bytes, translation fit
and apply, learning, routing and coordination compute. Matching aggregate
coupling weight is not enough.

**Nothing rewarded directly:** synchronization, agreement, specialization
and synergy are measured properties whose value must show up as task
outcome. The fixture stays standalone (no production or runtime change).
