# 138 Distributed compositional integration (protocol)

Date: 2026-12-03. Status: **complete** (H1, H2, H2b, H4, H3, H3.1 run and
confirmed on fresh seeds; oscillation direction closed). Results follow
each protocol below; the final summary is at the end. Follows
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

## H1 results: collective computation (2026-12-03)

Fixture `demo/composition_fixture.py`, seeds 3000-3009, 6 cells each holding
one binary factor behind a noisy sensor (local accuracy 0.887), queries
op(f_a, f_b) at a random asker. Composers: one-hidden-layer MLP (32 units,
60 epochs), equal training budget for every arm. Seed 1 was a smoke run.
Raw: `results/composition-h1/run.json`.

Instrument checks passed before scoring: XOR gives S = 1 bit and a copy
gives R = 1 bit under both BROJA and I_min.

| Arm | XOR | AND | OR | messages / floats per query |
| --- | ---: | ---: | ---: | --- |
| majority class | 0.511 | 0.757 | 0.752 | - |
| A independent | 0.504 | 0.726 | 0.713 | 0 / 0 |
| B central observer | 0.517 | 0.732 | 0.728 | 6 / 48 |
| C consensus hub | 0.499 | 0.724 | 0.725 | 6 / 24 |
| D routed beliefs | **0.759** | **0.879** | **0.875** | 2 / 2 |
| Draw routed raw state | 0.616 | 0.813 | 0.810 | 2 / 16 |

Paired XOR differences, mean [95% bootstrap]: D - A +0.255 [0.245, 0.263];
D - C +0.260 [0.245, 0.275]; D - B +0.241 [0.235, 0.248]; Draw - D
-0.143 [-0.164, -0.123]. Ceiling for XOR from two independent 0.887-accurate
beliefs is about 0.80; D reaches 0.76.

Paired intervention (one needed message replaced by "no message"): D falls
to 0.509 / 0.735 / 0.733, i.e. to the no-communication level; every query
needs both messages. PID of what the asker received, XOR: synergy 0.24
(BROJA) / 0.27 (I_min) bits, redundancy ~0; AND/OR mix unique, redundant
and synergistic parts as expected. BROJA returned small negative redundancy
(-0.02) on sampled XOR distributions: SLSQP precision, not a real value.

Robustness: with 4x hidden units and 3x epochs (seeds 3000-3001), B stays
at chance on XOR (0.50) and D still leads (0.69-0.70).

### What H1 establishes (level 2) and what it does not

Collective inference works: an asker computes XOR, which no cell can, from
two one-number messages, and removing either message removes the ability.
It is cheaper than every alternative.

The central observer failing is the informative result. Every needed fact
is available to it (the 136 sense of "collective information"), yet it
cannot compute the answer with the same learning budget, because it must
discover, per query, which two of six blocks matter. Routing, not
availability, is the bottleneck. Raw-state messages are worse than compact
beliefs because the asker must learn each sender's private coordinates;
that is where translation (Plato's key) would have to earn its cost.

Not established: routing in D is given. Discovering whom to consult is H2
(level 3), which this result makes the central question. Cells were not
co-trained, so preserved individual competence is trivially true here.

## H2 protocol: endogenous coordination (fixed before any H2 run)

H1 is preserved unchanged. Fixture `demo/coordination_fixture.py`, seeds
4000-4009 (engineering), reusing H1's cells. Each seed hides a random
factor-to-cell assignment. Every router sees only the question
(op, label a, label b) and whether its answer was correct; nobody sees
holders, decomposition or relevance labels. Every arm consults exactly two
cells per question (one per slot) and learns its own answer table
(per op, from the two received beliefs) from its own experience only.

Arms:
- **fixed**: true holders (reference; privileged, not a candidate).
- **random**: random ordered pair.
- **independent**: per (question, slot) UCB over cells, each consulted
  cell credited with the joint outcome (strong form of an additive learner).
- **combinatorial**: per-question UCB over all 30 ordered pairs (exact
  coalition values, no sharing across questions).
- **interaction**: proposed (as revised below). Coalition value
  = message evidence (|E[x y]| of each member's belief against the answer,
  per label) + member credit (outcome excess per label and cell) +
  coalition evidence (outcome excess of that pair on that question) +
  coalition-to-member transfer (a pair that worked on one question marks
  each member relevant to its label everywhere); UCB bonuses on members
  and pairs plus 5% random joint exploration.
- **central**: receives all six beliefs every question (6 messages), so it
  scores all 30 coalitions counterfactually with no exploration; on
  questions with 50+ observations it answers with the best coalition, on
  new questions it attends per label to the cell whose coalitions scored
  best elsewhere (question-conditioned relational routing).

**Engineering revisions (smoke seeds 1-2 only, before any 4000-series
run).** The interaction arm as first registered (softmax relevance with a
multiplicative interaction weight) learned nothing: true-pair rate 0.6-3.6%
against 3.3% chance. Diagnosis: one shared answer table was filled with
noise by wrong pairs, so it never learned XOR, so the right pair earned no
reward: a credit-assignment deadlock that hits every arm. Revisions, in
order: answer tables per (question, coalition) plus one per-op table fed
only by coalitions that have themselves shown value on their question
(applies to all learned arms); the scoring above; coalition-to-member
transfer, added when pure XOR still failed. The central control was given
cross-question attention after it failed every held-out question. A fourth
environment, **xor_only** (pure synergy, single messages carry no signal),
was added. No arm has forgetting, so adaptation after reassignment is
expected to be slow for all learned arms.

Phases: 6000 training questions over 10 of 15 label pairs (5 held out),
then a frozen greedy test on 2000 questions from trained pairs and 2000 from
held-out pairs; then the holders are reassigned and 4000 more online
questions measure adaptation. Environments: **compose** (XOR/AND/OR), **xor_only**,
**null** (op copy: answer f_a, slot b irrelevant), **redundant** (5 factors,
one held by two cells, one cell holds none).

Costs: messages per question (2, central 6) and routing operations per
question (independent 12, combinatorial 30, interaction 30, central 60).
Exploration consultations are messages and are counted.

Predictions (engineering seeds; 95% bootstrap over seeds):
- P1 interaction reaches 0.95 x fixed rolling accuracy (window 500) in
  fewer questions than independent and combinatorial.
- P2 held-out pairs: interaction within 0.05 of fixed on frozen test;
  independent and combinatorial near random there.
- P3 regret (sum of fixed minus arm, training phase): interaction lowest
  among non-central learners.
- P4 central matches or beats interaction accuracy at 3x messages.
- P5 after reassignment interaction recovers to 0.9 x fixed; recovery
  time reported for all arms.
- P6 null environment: interaction no better than independent.
- P7 redundant environment: report accuracy and the rate of consulting both
  holders of the duplicated factor when only one is needed.
Failure of P1-P3 means interaction-aware routing does not earn its cost.

## H2 results: endogenous coordination (2026-12-03)

Seeds 4000-4009, four environments, raw `results/coordination-h2/run.json`.
Frozen greedy accuracy (trained pairs / held-out pairs), rolling accuracy
over the last 1000 training questions, regret against fixed routing:

| Env | fixed | random | independent | combinatorial | interaction | central |
| --- | --- | --- | --- | --- | --- | --- |
| compose | .863/.860 | .677/.667 | .691/.669 | .688/.665 | **.850/.860** | .861/.670 |
| xor_only | .793/.800 | .516/.513 | .667/.521 | .643/.510 | **.755/.696** | .793/.578 |
| null | .883/.889 | .603/.563 | .882/.560 | .878/.563 | **.882/.889** | .883/.582 |
| redundant | .860/.860 | .663/.677 | .720/.677 | .701/.672 | **.852/.823** | .858/.678 |
| regret (compose / xor) | 0 / 0 | 1062 / 1648 | 1073 / 1432 | 1052 / 1615 | 811 / 966 | 893 / 245 |

Messages per question: 2 for every arm except central (6). Routing
operations: independent 12, combinatorial and interaction 30, central 60.

| Prediction | Result | Verdict |
| --- | --- | --- |
| P1 reaches 0.95 x fixed faster | interaction 10/10, 8/10, 10/10, 10/10 seeds (median 3362, 5091, 1240, 2538 questions); independent and combinatorial 0/10 everywhere | supported |
| P2 held-out within 0.05 of fixed | compose 0.000, null 0.000, redundant -0.037 [-0.075, 0]; xor_only -0.104 [-0.176, -0.036]; independent/combinatorial at random level | supported except pure XOR |
| P3 lowest regret of non-central learners | all four envs; interaction - independent regret -261 [-345, -172] compose, -466 [-596, -291] xor_only | supported |
| P4 central matches at 3x messages | trained pairs +0.011 [0.006, 0.016] compose; but held-out 0.67 vs 0.86 | supported on trained, fails transfer |
| P5 recovers to 0.9 x fixed after reassignment | 6/10, 4/10, 9/10, 9/10 seeds; central 0/10 | partial |
| P6 null: interaction no better than independent | +0.329 held-out, regret -645 | refuted |
| P7 redundant: both duplicate holders consulted | interaction 4.4%, random 5.9% | low waste |

> **Superseded comparisons (2026-12-03).** The H2 comparisons against
> `independent` and `combinatorial` are inflated: those arms fed their
> transferable answer table from every coalition (see H2b, confound). The
> H2b ablation, with one answer mechanism for every arm, replaces them.
> H2's absolute numbers for `fixed`, `interaction` and `central` stand.

### Reading

Cells learn whom to consult from outcomes alone, including when either
message alone is worthless. Independent per-sender credit and exact
per-question coalition bandits both fail to get there in 6000 questions;
the difference is structure sharing. A coalition that works on one question
tells the population something about each member that transfers to
questions never asked. That transfer is why interaction routing matches
fixed routing on held-out questions in three environments and why a
central learner seeing three times the messages does not: central is exact
per question but transfers poorly.

The refuted P6 matters for interpretation. The null environment was
meant to show no benefit from interaction awareness, yet interaction still
won because the benefit there comes from transfer of member credit, not
from the pairwise term. These results support "learned, transferable
coalition structure", not "pairwise interaction modelling" specifically.
An ablation (interaction arm without coalition evidence and without
transfer) would separate them; not run.

Limits: the interaction arm was revised four times on smoke seeds after
the registered form failed (see engineering revisions), so 4000-4009 are
engineering seeds and a fresh confirmatory series is still owed. Pure
synergy is solved on trained questions but transfers only partly. No arm
forgets, so adaptation after reassignment is slow for every learner and
central never recovers. Routing for two-factor questions with six cells is
a small search space; scaling is untested.

## H2b: ablation and adaptation (engineering, seeds 4000-4009)

Fixture `demo/coordination_ablation_fixture.py` (H2's fixture and results
unchanged). Raw: `results/coordination-h2b/ablation-eng.json`,
`adapt-eng.json`.

**Confound found in H2.** H2's `trusted()` returned True for every arm
except interaction, so the independent and combinatorial arms fed their
transferable answer table from every coalition, including wrong ones. In
H2b every learned arm shares the repaired answer mechanism, the same
exploration (5% random, UCB on members and coalitions) and the same
observations.

**Privileged-information audit.** Learned arms receive `holders=None`;
any access would raise. Their features are the question, the two received
beliefs, their own correctness, and their own counts. The world's
label-to-factor mapping, holders and decomposition are not visible.

Arms: A members per question; B members per label (transfer); C A plus
coalition evidence (interaction); D0 B plus C; D D0 plus the
coalition-to-member bridge (= H2's interaction arm; reproduces it, 0.868 /
0.869 on smoke seed 1).

Frozen accuracy, trained / held-out, and regret:

| Env | A | B (transfer) | C (interaction) | D0 (both) | D (both + bridge) | fixed |
| --- | --- | --- | --- | --- | --- | --- |
| compose | .707/.621, 1508 | .848/.860, 1318 | .718/.633, 1328 | .809/.845, 1141 | .845/.860, 872 | .863/.860 |
| xor_only | .556/.520, 1629 | .543/.521, 1684 | .662/.511, 1425 | .750/.703, 1198 | .739/.723, 1169 | .793/.800 |
| null | .883/.562, 594 | .883/.889, 472 | .882/.561, 502 | .883/.889, 411 | .883/.889, 402 | .883/.889 |
| redundant | .748/.635, 1246 | .857/.792, 904 | .774/.641, 1122 | .844/.802, 752 | .853/.789, 632 | .860/.860 |

Routing operations per question: 78 for A-D0, 2,200-6,400 for D (the
bridge scans every question's coalition table). Retained state: 3,000-14,000
floats; D is smallest because it concentrates consultations.

Reading: transfer explains the null and compose advantage (B - A held-out
+0.327 null, +0.239 compose); interaction modelling changes nothing there.
Under pure synergy transfer alone fails (B 0.52) and interaction alone does
not transfer (C held-out 0.51); together they work (D0 - B held-out +0.182
[0.109, 0.253]). The bridge adds speed in compose (D - D0 regret -269) at
~80x routing cost, and no significant accuracy anywhere.

Adaptation (arms B and D; 6000 questions after training; recovery = first
point where rolling-200 accuracy reaches 0.9 x fixed). D, compose:

| Mode | stable | abrupt (recovery median) | drift (changes recovered) | recurring, first 500 after return (fixed 0.86) |
| --- | --- | --- | --- | --- |
| none | .825 | .713 (2428) | .712 (26/30) | .681 |
| exp g=0.98 | .802 | .754 (751) | .749 (30/30) | .659 |
| window 50 | .771 | .733 (754) | .709 (28/30) | .652 |
| change-point | .802, 17 false detections | .724 (2013) | .734 (30/30) | .656 |

Forgetting badly hurts transfer-only B in a stable world (exp 0.672 vs none
0.818: unnecessary relearning). No mode retains earlier competence when an
old assignment returns; change-point archiving did not help. In xor_only,
D's recovery is slow under every mode (3000+ questions, 7-8/10).

### Frozen confirmatory protocol (set before any 5000-series run)

Selected mechanisms: A, B, C, D0, D (forgetting none) for the ablation; D
under none, exp, window and cpd for adaptation, parameters as above. No
code change after this commit. Seeds 5000-5019; 95% bootstrap over seeds.

- K1 transfer: B - A held-out > 0, lower bound > 0, in compose and null.
- K2 transfer explains null: D - B held-out in null within +/-0.02.
- K3 synergy needs both: in xor_only D0 - B held-out lower bound > 0, and
  C - A held-out interval includes 0.
- K4 bridge buys speed: D - D0 regret upper bound < 0 in compose.
- K5 forgetting helps change: D compose, exp - none accuracy lower bound > 0
  in abrupt and drift; stable cost exp - none > -0.04.
- K6 retention (predicted failure): no mode reaches 0.9 x fixed in the first
  500 questions after a recurring assignment returns.
Costs reported: routing operations, updates, exploration messages,
retained state, counterfactual evaluations (0 for all H2b arms).

## H2b confirmatory results (seeds 5000-5019, no changes after dd25ea3)

Raw: `results/coordination-h2b/ablation-confirm.json`, `adapt-confirm.json`.

| Prediction | Result | Verdict |
| --- | --- | --- |
| K1 transfer helps | B - A held-out compose +0.229 [0.220, 0.237], null +0.323 [0.316, 0.329] | confirmed |
| K2 transfer explains null | D - B held-out null 0.000 [0, 0] | confirmed |
| K3 synergy needs both | xor_only D0 - B +0.111 [0.066, 0.158]; C - A -0.002 [-0.009, 0.006] | confirmed |
| K4 bridge buys speed | compose D - D0 regret -293 [-365, -215] at ~80x routing ops | confirmed |
| K5 forgetting helps change | exp - none abrupt +0.029 [0.016, 0.042], drift +0.030 [0.022, 0.038]; stable -0.028 [-0.034, -0.021] | confirmed |
| K6 no retention on recurrence | first 500 after return 0.66-0.69 for every mode vs fixed 0.87 | confirmed (predicted failure) |

Held-out accuracy (fixed in brackets): compose D 0.866 (0.866), xor_only D
0.745 (0.799), null 0.889 (0.889), redundant 0.844 (0.861). Change-point
mode raised 15 false invalidations per stable run. Not predicted: in
xor_only the bridge also improved transfer (D - D0 held-out +0.102 [0.039, 0.164]),
which the engineering seeds did not resolve.

**Conclusion for H2.** The advantage is transferable relational knowledge:
what the population learns about which cell answers for which label. It
explains the gain wherever single messages carry signal. Explicit coalition
evidence adds independent value only under synergy, and only together with
transfer. Discounting evidence trades about 0.03 stable accuracy for about
0.03 faster adaptation. None of the forgetting schemes tested separates
historical from current competence: returning to a previously learned
assignment costs as much as a new one. That is the open H4 problem.

## H4: contextual organizational memory (run before H3)

Fixture `demo/organizational_memory_fixture.py`, built on the frozen H2b
learner D (H2b fixtures unchanged). The snapshot is a copy of the learner's
own evidence stores, so no second memory system is introduced; mapping onto
BrainOS developmental memory and communication ownership is later work.
After initial training (6000 questions), six scenarios run four 2000-question
segments: stable, abrupt (one new assignment), drift (one swap per
segment), recurring (R2, R1, R2, R1), novel (four new assignments),
similar (R2, R1', R1, R1', where R1' differs from R1 by one swap). No arm
sees holders or regime identity except `fixed` and the diagnostic `oracle`.

Arms: none, exp (best H2b baseline), cpd, cache (restore the
best-explaining snapshot on a performance drop, no revalidation), com
(rank snapshots by how well they explain recent outcomes, route by the best
for 80 questions, keep it only if calibrated, else open a new regime),
oracle (restore by true assignment at the true change).

**Engineering (seeds 4000-4009), two revisions.** (1) The first com
accepted a snapshot if its success stayed within 0.12 of its recorded
level; wrong snapshots passed because AND/OR questions score ~0.75 under
almost any routing (2.5-6 false recalls per run, losing to exp everywhere
except recurring pure XOR). It now requires calibration: outcomes must
match the snapshot's own predicted success for the coalitions it chose
(mean residual >= -0.08, 40+ scored questions); detection window
100 -> 150. (2) Memory arms now share exp's random stream, so they are
identical to exp until memory first acts. Raw: `results/org-memory-h4/
memory-eng*.json`.

Engineering result after revision 2: com - exp within 0.01 in stable,
abrupt, drift, novel and similar; recurring +0.016 (compose), +0.036 (xor);
first 500 questions after a return +0.035 [0.020, 0.050] compose, +0.062
[0.029, 0.096] xor, against oracle +0.110 / +0.129. Cache: 4-21 false
recalls per run. Storage: com 3.5x exp (snapshots).

**Bridge (engineering).** Recomputing the bridge table every 100 updates
(amort) matches the full bridge (compose held-out 0.860 both; xor 0.730 vs
0.693) at 84 vs 3,740 routing ops per question in compose; gating it to new
questions saves less and loses speed.

### Frozen H4 confirmatory protocol (set before any 6000-series run)

Code frozen at this commit. Seeds 6000-6019, envs compose and xor_only,
95% bootstrap over seeds, contrasts paired by seed.
- M1 retained competence: recurring, first 500 after a return, com - exp
  lower bound > 0 in both envs.
- M2 stable cost: com - exp lower bound > -0.02 in both envs.
- M3 unfamiliar adaptation: abrupt and novel, com - exp mean >= -0.015 in
  both envs.
- M4 false recall: com mean false recalls <= 1 per run in every scenario;
  cache > com in novel.
- M5 gap to ceiling (expected): oracle - com return500 lower bound > 0.
- M6 deceptive similarity: similar, com - exp return500 interval includes 0.
- B1 amortized bridge: amort - full held-out lower bound > -0.03 in both
  envs, at < 5% of full routing ops.
- B2 amort - D0 held-out lower bound > 0 in xor_only.
Costs reported: revalidation questions, storage floats, routing ops, false
recalls, missed recalls, new regimes, detections.

## H4 confirmatory results (seeds 6000-6019, no changes after 199007a)

Raw: `results/org-memory-h4/memory-confirm.json`, `bridge-confirm.json`.

| Prediction | compose | xor_only | Verdict |
| --- | --- | --- | --- |
| M1 return500 com - exp > 0 | +0.040 [0.028, 0.051] | +0.029 [0.008, 0.053] | confirmed |
| M2 stable cost > -0.02 | -0.001 [-0.002, 0] | -0.001 [-0.004, 0] | confirmed |
| M3 abrupt / novel >= -0.015 | +0.001 / 0.000 | -0.008 / 0.000 | confirmed |
| M4 false recalls <= 1; cache > com | max 0.65 per run; cache 19.4 | max 0.35; cache 21.6 | confirmed |
| M5 gap to oracle remains | 0.063 [0.056, 0.071] | 0.102 [0.083, 0.119] | confirmed |
| M6 similar: no return gain | +0.001 [-0.008, 0.011] | +0.001 [-0.017, 0.019] | confirmed |
| B1 amort vs full >= -0.03, ops < 5% | +0.004 [0, 0.011], 2.3% ops | +0.031 [-0.042, 0.101], 4.6% ops | compose confirmed; xor inconclusive (wide) |
| B2 amort - D0 > 0 in xor | | +0.086 [0.017, 0.152] | confirmed |

Levels after a return (first 500 questions): compose com 0.711, exp 0.672,
oracle 0.775, fixed 0.862; xor com 0.594, exp 0.565, oracle 0.696, fixed
0.799. Costs: 0-23 revalidation questions in stable runs, 156-335 in
recurring and novel runs; storage 3.2-3.8x exp; 0.1-0.25 missed recalls
per recurring run.

**Conclusion for H4.** Organizational competence can be retained and
selectively reactivated from outcome evidence alone, without hurting the
stable world or adaptation to genuinely new regimes, provided recall is
gated by calibration rather than by performance level: an uncalibrated
cache recalls the wrong regime about 20 times per run. The recovered
amount is a third to two fifths of what perfect regime identification
would give; the gap is plausibly the detection delay (150-question window)
plus revalidation before recall begins (not measured). Deceptively similar regimes are
correctly not recalled, but are also not exploited (the 4/6 of knowledge
still valid in R1' is not reused). The bridge does not need to run every
question: amortized every 100 updates it is at least as good in compose
at 2% of the routing work.

Open: faster regime detection (the main gap to the oracle), partial
recall for similar regimes, and placing snapshots in BrainOS's developmental
memory rather than a fixture copy.

## H3: temporal coordination of learned coalitions

Fixture `demo/temporal_coordination_fixture.py`. Deferred from H4, recorded
as future work: faster regime detection and partial recall of similar
regimes.

Routing is identical for every arm: each activity knows its cells (the end
state H2/H4 learn). Arms differ only in when cells send, and oscillation
never decides relevance. Activities arrive asynchronously; each needs two
cells, then a third (dependency); inputs become available after random
delays; factors flip (hazard 0.06), and answers are scored against the
world at completion, so poorly aligned or delayed sampling is penalized.
Deadlines 12-36 ticks, one send per cell per tick, a channel budget of 4
messages per tick, two hub cells. Environments: concurrent (0.35
activities/tick), contended (0.6), null (no flips, disjoint cells,
unlimited channel: timing should not matter). Arms: A always-on, B time
slicing, C event-driven FIFO, D earliest-deadline gang scheduler, E one
Kuramoto phase per cell, F one phase per cell-activity binding (alignment
within an activity, repulsion between one cell's activities), F0 = F
without repulsion. Each arm's parameters were grid-searched on engineering
seeds 7000-7009 (`results/temporal-h3/grid-eng.json`) and the best kept.

Engineering result (utility = correct before deadline; concurrent /
contended): D 0.759 / 0.752, A 0.745 / 0.710, B 0.710 / 0.701, C 0.702 /
0.693, F 0.666 / 0.669, F0 0.660 / 0.656, E 0.221 / 0.032. E fails because
hub cells pull every phase into one global rhythm, which jams the hubs
(starvation 7-22%). D aligns stage-one samples exactly (spread 0) at 2.99
messages per activity; F's phases align them only approximately (spread
0.7) and wait for the next wrap.

### Frozen H3 confirmatory protocol (set before any 7100-series run)

Seeds 7100-7119, selected settings as in the fixture, 95% bootstrap.
- T1 adoption test: F - D utility lower bound > 0 in concurrent or
  contended. Predicted to fail (D - F > 0 in both).
- T2 binding beats cell phase: F - E lower bound > 0 in both.
- T3 separation: F - F0 utility > 0 and F blocks fewer sends than F0 in
  contended.
- T4 null: every arm except E within 0.015 of D.
- T5 D matches always-on at lower cost: D - A lower bound > -0.01, and D
  sends fewer messages per activity.

## H3 confirmatory results (seeds 7100-7119, no changes after c5008e7)

Raw: `results/temporal-h3/confirm.json`. Utility, concurrent / contended /
null: D 0.763 / 0.759 / 0.991; A 0.746 / 0.709 / 0.991; B 0.715 / 0.701 /
0.987; C 0.702 / 0.701 / 0.991; F 0.672 / 0.667 / 0.982; F0 0.671 / 0.655
/ 0.981; E 0.223 / 0.034 / 0.980.

| Prediction | Result | Verdict |
| --- | --- | --- |
| T1 F beats D (adoption) | F - D -0.091 [-0.098, -0.084] concurrent, -0.092 [-0.097, -0.087] contended | fails, as predicted: oscillation not adopted |
| T2 binding beats cell phase | F - E +0.450, +0.633 | confirmed |
| T3 separation helps under contention | F - F0 +0.012 [0.006, 0.019]; blocked sends 0.87 vs 1.67 | confirmed (small) |
| T4 null: timing irrelevant | all arms but E within 0.010 of D | confirmed |
| T5 D matches always-on, cheaper | D - A +0.016 / +0.050; 2.99 vs 4.65-4.90 messages | confirmed |

**Verdict for H3.** Within this model, oscillatory coordination does not
earn a place: a deadline-aware gang scheduler beats the best oscillator by
0.09 utility with fewer messages and far less compute. The parts of the
harmonic idea that survive are structural, not oscillatory: coordination
must be per activity binding rather than per cell (one phase per cell
collapses at shared hubs), and a shared cell's activities must be kept
apart (separation helps). An explicit scheduler does both exactly.

Scope and the one open door: D is centralized (it sees every deadline and
readiness state). Oscillators are decentralized. Whether binding-level
phases beat an equally decentralized scheduler (local negotiation, no
global view) was not tested; that is the only form in which oscillation
might still pay. Results across 136-138: consensus (136), phase-gated
estimation (137) and oscillatory scheduling (H3) are all rejected;
collective computation (H1), learned transferable organization (H2) and
calibrated organizational memory (H4) are supported in their fixtures.

## H3.1: decentralized coordination (final oscillation test)

Fixture `demo/decentral_coordination_fixture.py`. No arm except the
idealized reference G0 has free global knowledge. 32 cells (64 in large),
asynchronous arrivals, two-stage activities whose stage-2 cell changes in
30% of activities, every message (data or control) delayed 2 ticks and
sharing one channel budget, temporary cell failures, hub cells. Data
messages can be overheard by an activity's other cells; only the
oscillators use this, as free synchronization pulses. Arms: G0 idealized
global EDF gang; G global EDF that pays for readiness reports, completion
notices and commands; B local earliest-deadline; D local event-driven; C
reservation and negotiation; E pulse-coupled binding oscillators; F hybrid
(local EDF, stage-1 sends gated by phase). Two fixes on smoke seed 1 before
any comparison: C's handler recorded the wrong cell as ready (deadlock);
flip hazard 0.04 -> 0.015 (at 0.04 every arm sat near 0.6 accuracy).

Engineering (seeds 8000-8009, oscillator settings grid-searched), utility
base / large: G0 0.677 / 0.668, B 0.663 / 0.653, D 0.663 / 0.653, F 0.638
/ 0.645, E 0.644 / 0.640, C 0.453 / 0.512, G 0.032 / 0.019. Paying for
central knowledge saturates the channel (7.5 control messages per
activity). Explicit negotiation pays round trips in latency. Oscillators
need no negotiation but send more data (4.0-4.7 vs 2.9 per activity) and
wait for phase.

### Frozen H3.1 confirmatory protocol (seeds 8100-8119)

- V1 adoption: E or F minus B, lower bound > 0 in base or large. Predicted
  to fail. If it fails, the oscillation research direction is closed.
- V2 oscillators beat negotiation: E - C and F - C lower bound > 0 in both.
- V3 central knowledge does not pay: B - G lower bound > 0 in both.
- V4 local scheduling is near ideal: G0 - B < 0.03 in both.
- V5 null: B, D, E and F within 0.02 of G0.

## H3.1 confirmatory results (seeds 8100-8119, no changes after 6ca0198)

Raw: `results/decentral-h31/confirm.json`. Utility base / large / null:
G0 0.671 / 0.674 / 0.977; B 0.657 / 0.659 / 0.977; D 0.656 / 0.659 /
0.977; F 0.635 / 0.650 / 0.969; E 0.636 / 0.644 / 0.961; C 0.458 / 0.510 /
0.921; G 0.042 / 0.024 / 0.720.

| Prediction | Result | Verdict |
| --- | --- | --- |
| V1 oscillator beats local EDF | E - B -0.020 / -0.015; F - B -0.022 [-0.025, -0.019] / -0.009 [-0.011, -0.007] | fails, as predicted |
| V2 oscillators beat negotiation | E - C +0.178 / +0.135; F - C +0.177 / +0.141 | confirmed |
| V3 paid central knowledge loses | B - G +0.615 / +0.635 | confirmed |
| V4 local near ideal | G0 - B 0.014 / 0.015 | confirmed |
| V5 null within 0.02 of G0 | B, D 0.000; F 0.008; E 0.016 | confirmed |

Messages per activity (data + control): B 2.86 + 0.97, E 3.97 + 2.87, F
4.65 + 2.87, C 2.68 + 6.28, G 2.45 + 7.45.

**The harmonic oscillation direction is closed.** Against equally informed
decentralized alternatives, oscillators beat explicit negotiation (which
pays round trips) and paid central scheduling (which saturates the channel),
but lose to plain local earliest-deadline sending, which gets within 0.015
of an omniscient scheduler for free. Pulse coupling coordinates without
control messages, yet the coordination it buys is worth less than the data
it spends and the phase it waits for. Scope: in these worlds message
latency dominates and exact alignment adds little (G0 - B 0.015), which
limits how much any coordinator can gain; F's deficit shrinks with scale
(-0.022 at 32 cells, -0.009 at 64), not tested further.

## Status of the harmonic research line (136-138)

Rejected in tested settings: consensus representation (136), phase-gated
distributed estimation (137), oscillatory scheduling against central (H3)
and local (H3.1) controls. Supported in their fixtures: collective
computation (H1), learned transferable organization (H2, H2b), calibrated
contextual organizational memory (H4), activity-level rather than
cell-level coordination (H3), amortized coalition-to-member bridge (H4).
Carried to H5: routing, transfer, interaction evidence, calibrated recall;
coordination by local deadline-aware scheduling. Open: faster regime
detection, partial recall of similar regimes, placement in BrainOS
developmental memory.

Working name for the surviving line: **Adaptive Collective Cognitive
Organization (ACCO)**. Harmonic research is its historical origin;
oscillation is not an architectural dependency. Next step per STATUS:
integrate H2/H4 into existing owners before H5.
