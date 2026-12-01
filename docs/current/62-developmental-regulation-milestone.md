# Developmental Regulation — First Integrated Core Milestone (doc 62; was 52)

Status: DESIGN / INVESTIGATION round. No core mechanisms implemented,
no live-run policies changed, Goal-0 scientific execution remains
blocked pending independent source certification (doc 49).

Terminology (principal, adopted demo-wide): a node's **goal** is
what it is for (enduring purpose); its **intent** is the actions
it selects now to pursue that goal (train, execute a response,
send intel, request corroboration from a neighbour). Nodes are
NOT predefined: every node starts blank, with no assigned role or
goal. What a node is for must be formed by the system and only
described post-hoc from measured evidence (gain-mask focus,
campaign competence) — e.g. a node may *form into* identity
protection; it is never assigned it. The organisation's purpose
sits above formed node goals; intent is always an action stream,
never a second purpose.

## 1. Economics probe audit + corrected interpretation

Source: demo/economics_probe.py; raw: results/cyber-economics/.

Confirmed equivalent: same campaign streams per (seed, cycle) for
every arm; same 8M capacity; same probe/deployment semantics;
charged read from the budget ledger. Paired per-seed statistics
(8 seeds, t-CI):

| Comparison | Paired Δ deploy MSE | 95% CI | Wins |
|---|---|---|---|
| develop − solo | +0.0250 | [+0.0049, +0.0451] | solo 7/8 |
| fixed − solo | +0.0215 | [+0.0111, +0.0319] | solo 8/8 |
| expand − solo | +0.0010 | [−0.0036, +0.0056] | 4/8 |
| develop − fixed | +0.0035 | [−0.0230, +0.0300] | 4/8 |

Corrections and confounds, honestly:
- Self-loop artefact: learned mode with 1 net creates a FIXED_GRAPH
  self-edge. Sensitivity run (edge_mode=none): solo 0.146 vs 0.148
  with the loop — artefact negligible, conclusion unchanged.
- Budget exhaustion is a real mechanism, not a bookkeeping trick:
  both populations charge the full 8.00M cap on every seed while
  solo charges 2.41–2.55M. Populations literally spend themselves
  into refusal; that IS the economic failure under investigation.
- Training opportunity differs by construction (8 nets share slots);
  that difference is the treatment, but it means "capacity" was
  equal while "per-learner training" was not — noted, not hidden.
- Prediction MSE is not application-purpose fulfilment; insider
  MSE is reported separately precisely because purpose-weighted
  harm differs by campaign.
Bounded finding: under these conditions (schedule, funding, 40
cycles), organisational complexity developed faster than useful
competence. Not a universal claim about cellular organisation.

## 2. Capability-bottleneck investigation design

Question: why do learners fail on hard regimes (insider 0.335–0.59)?
Nine competing explanations (external review §B): training,
capacity, observations, temporal context, representation,
cross-regime conflict, routing, coordination overhead,
irreducible uncertainty. Discriminating interventions, each
cheap and application-independent:
- Training: 4× epochs for the best solo net on insider only.
  MSE falls ⇒ training-bound; flat ⇒ not.
- Capacity: width 6→12→24 solo. (Expand arm already suggests no.)
- Observations: ablate each input family; add the withheld family
  (e.g. process lineage) as a 5th feature in a fixture env.
- Temporal context: give the learner a lagged window (t−1..t−3)
  vs instantaneous features.
- Cross-regime conflict: train insider-only vs mixed-schedule;
  measure interference directly.
- Routing: oracle per-regime deploy vs label-blind deploy gap.
- Irreducibility: Bayes-style floor — fit on unlimited data from
  the generator; residual is the noise floor nobody can beat.
Decision rule: whichever intervention closes ≥50% of the
insider-to-floor gap names the bottleneck class; the rest are
demoted, not debated.

## 3. Existing-core integration / dependency map

Reuse, do not rebuild (no second cognitive architecture):
- Purpose/authority: Authority + Scope (permits per operation).
- Governance of spend: Budgets hold/charge/release + audit.
- Memory of record: Store journal (hash-chained, replayable).
- Learners: TinyNet/Forest (train, grow width, consult edges).
- Lifecycle: Lifecycle (dorm/wake/retire) — exists, unwired in demo.
- Valuation helpers: valuation.py (marginal_gain, voi_net,
  lifecycle_costs, regret, GainPerCost) — pure, currently partial.
- Diagnosis: goal0_seq.SequentialGoal0 (accumulator → executed
  investigations → posterior → cause-independent resolution) is
  the cognitive loop to generalise; goal0.py stays deprecated.
- Scheduling: Scheduler + Medium (exists via Runtime; demo bypasses).
Gaps requiring generalisation: goal0_seq is episode-shaped and
cause-taxonomy-shaped; a controller needs deficiency-shaped,
open-taxonomy operation. That is the design problem of §4.

## 4. Minimal developmental-controller specification

A logical responsibility, not a central executive cell. Loop:
purpose → outcomes → actionable deficiency → competing
explanations → governed information acquisition → belief revision
→ candidate responses → valuation → governed execution →
outcome evaluation → retain/reject/suspend. Invariants:
- No development without a named deficiency or opportunity.
- UNKNOWN (unestimable value) stays distinct from negative value.
- Every candidate carries: purpose addressed, causal hypothesis,
  evidence, expected benefit, uncertainty, immediate + future
  costs, adverse risk, evaluation plan, rollback condition.
- Ordinary operation is always a competing candidate ("do
  nothing / keep adapting" can win).
- Trials are bounded, journaled, and reversible where possible.

## 5. Common valuation contract + open questions

Contract fields per candidate operation: purpose_id, deficiency,
hypothesis, evidence_refs, benefit_estimate (with estimator id),
uncertainty, cost_now, cost_future (maintenance/coordination),
risk_adverse, evaluation (metric, horizon, baseline), retention
rule. Different operation classes use different estimators
(E-class: execution, information, relationship, capacity,
creation); the contract is shared, the estimators are not, and
no arbitrary conversion to one scalar is mandated.
Open mathematical questions (explicitly unresolved): comparing
incommensurable benefits under a hard budget without a common
currency; pricing maintenance of a capability not yet used;
valuing information whose benefit is a better future decision;
handling fat-tailed adverse risk vs expected-value comparisons;
when to buy exploration vs accept irreducible uncertainty.

## 6. First controlled integration experiment (proposal)

One competent learner (solo arm as-is) in four fixture conditions
with distinguishable bottlenecks: (a) simple/predictable — correct
answer is remain solo; (b) missing observations — acquire info;
(c) genuine capacity limit — expand; (d) irreducible — defer and
say so. Alternatives: none, ordinary adaptation, extra training,
information acquisition, capacity expansion (division/comms only
in a second round, after their evaluation semantics exist).
Controls: fixed policies per condition, random admissible
selection, equal-funded arms. Organism never sees the bottleneck
label. Success = appropriate selection rate, outcome improvement,
retention correctness, and avoided expenditure — never the count
of developmental operations. Fixtures synthetic, seeds fresh and
unspent, seals untouched.

## 7. Implementation sequence (existing components first)

1. goal0_seq generalisation sketch → deficiency/operation types.
2. valuation.py contract types (dataclass-free dicts, repo style).
3. Controller as a library caller of Authority/Budgets/Store —
   no new kernel machinery until a fixture demands it.
4. Fixture environments (demo-side or src exp_* style, synthetic).
5. Experiment runner paired-seed, charged+metered accounting.
6. Only then: division/communication as candidate operations via
   Lifecycle, with child retention earned by marginal contribution.

## 8. Acceptance / falsification

Accept if, on fresh seeds: the controller selects the
condition-appropriate response significantly above random and
fixed policies, retains only changes that improve measured
outcomes, and a solo organisation remains optimal indefinitely
in condition (a). Falsified if: it develops in condition (a/d)
at above-control rates, retained changes do not beat their
equal-funded alternatives, or uncertainty is collapsed into
point scores to force decisions. A bounded negative here is a
publishable result, preserved like doc 48/49 — not tuned away.
