# Relational Learning Track: Information Economics and Emergent Cooperation (Research Only)

> Renumbered 30 → 38 (2026-12-01 docs overhaul): two files shared
> number 30. Citations to "doc 30" in docs 31–37 mean
> [30-m1-execution.md](30-m1-execution.md); this track was the
> uncommitted second 30 and is now doc 38. Content unchanged.

Status: OPEN RESEARCH TRACK. No implementation, no protocol change,
no M1 scope change, no new mechanism. Minimal-origin direction and
all sealed evidence stand. This document maps the proposal to
textbook terminology, audits current code against it, and derives
falsifiable follow-ups.

Terminology rule for this track: use the textbook term, not the
proposal's working name. §1 is the binding glossary.

## 1. Terminology map (working language -> textbook term)

| Working phrase | Textbook term | Why the distinction matters |
| --- | --- | --- |
| "good job" feedback | Counterfactual contribution / advantage | A reward for changing behaviour is not a reward for improving the objective; only the counterfactual separates them |
| influence | Causal influence / interventional effect, `do(m)` | Correlation between message and receiver action is not influence; see §3 |
| usefulness | Counterfactual performance gain, value of information | Measured against a control, net of cost; see §5 |
| connection strength (single number) | Synaptic weight vs eligibility trace vs reputation state | Three different objects with different dynamics; collapsing them is the error §2 warns against |
| novelty / redundancy | Conditional mutual information; redundancy vs synergy (Partial Information Decomposition) | A source can be reliable yet carry zero conditional information |
| sender learning to teach | Learned communication policy; teacher-student / deep mutual learning; costly signalling | The policy maps observations plus recipient model to messages, priced by cost |
| economic rewards | Resource allocation by marginal productivity; mechanism design; congestion pricing | Feedback is evidence, not currency; allocation stays governed |
| monopoly | Preferential attachment (Barabási–Albert); Matthew effect; competitive exclusion | Success-breeds-success has a known degree dynamics; name it so its cures transfer |
| nodes gaming feedback | Reward hacking / Goodhart's law; collusion; reciprocal altruism without enforcement | Pairwise mutual praise is a known equilibrium, not a surprise |
| multiple plasticities | Distinct literatures: synaptic plasticity; meta-plasticity / homeostatic plasticity; neural architecture search; mechanism design | Do not merge their timescales or state variables |

## 2. Foundations with derivations

### 2.1 Correlational plasticity: Hebbian, STDP, BCM, homeostasis

Standard Hebbian update:

```text
Δw_ij = η · x_i · y_j
```

Variants with stability: Oja (`Δw = ηy(x − yw)`), Bienenstock–Cooper–Munro
(sliding threshold θ_M separating potentiation from depression),
spike-timing-dependent plasticity (STDP: potentiation when pre precedes
post within ~10–20 ms, depression on the reverse order, with
exponential kernels). Textbook point: pure Hebbian rules are
correlational and unstable without normalization or homeostasis
(synaptic scaling, intrinsic excitability). They detect conjunction,
not value. Any BrainOS edge rule that strengthens on co-activity alone
inherits this: it will wire together cells that fire together even when
the conjunction buys nothing.

Primary sources: Hebb (1949); Bliss and Lomo (1973, long-term
potentiation); Bienenstock, Cooper, and Munro (1982); Markram et al.
(1997, STDP); Bi and Poo (1998); Turrigiano (2008, synaptic scaling).

### 2.2 Reward-modulated and three-factor rules

Reward-modulated Hebbian / reward-modulated STDP multiplies the
correlational term by a delayed scalar:

```text
Δw_ij ∝ R · e_ij(t)
de_ij/dt = −e_ij/τ_e + f(pre_i, post_j)
```

`e_ij` is the eligibility trace: a synapse-local memory of recent
co-activity that bridges the temporal gap between activity and reward.
The third factor `M(t)` (phasic dopamine in biology; a scalar
performance signal in models) gates consolidation. Frémaux and
Gerster's review formalises this as the neo-Hebbian three-factor
class: pre factor × post factor × modulator. Textbook cautions:

- The modulator is typically global/broadcast, so assignment is
  temporally but not structurally precise; traces carry the structure.
- Variance is high; baselines and critics exist to reduce it, not to
  add intelligence.
- Three-factor rules inherit the stability problems of §2.1 unless
  paired with decay, bounds, or homeostasis.

Relevance: the proposal's `r_{i→j}` is a candidate third factor. The
correct textbook reading is narrow: it is a pairwise, delayed,
possibly counterfactual modulator acting on a trace of `i→j`
co-activity, not a generic "reward."

Primary sources: Schultz, Dayan, and Montague (1997, dopamine as
prediction error); Izhikevich (2007, distal reward / STDP with traces);
Frémaux and Gerstner (2016); Gerstner et al. (2018).

### 2.3 Multi-agent reinforcement learning and emergent communication

Decentralised partially observable Markov decision process
(Dec-POMDP): each agent sees a private observation, acts, and (in the
cooperative case) shares a team reward. Two textbook problems dominate:

1. Non-stationarity: from any one agent's view the environment moves
   because peers learn.
2. Multi-agent credit assignment: one team number cannot say who helped.

Emergent-communication methods (RIAL/DIAL, CommNet, TarMAC, IC3Net)
learn a communication policy `π_i(m | o_i, h_i)` jointly with action
policies, usually by backpropagation through a differentiable channel
or by REINFORCE through a discrete one. The known failure mode is
communication without positive listening: messages that change nothing,
or that the receiver cannot decode. Metrics that only record channel
activity therefore overclaim.

The proposal's `m_{i→j} = π_i(x_i, c_j)` is exactly a
context-conditioned communication policy where `c_j` is a recipient
model (history, competence estimate, context). Textbook name:
learned, targeted, context-conditional communication. The hard part is
not writing the function signature; it is learning `c_j` without a
central observer and without the sender overfitting to one recipient.

Primary sources: Foerster et al. (2016, RIAL/DIAL); Sukhbaatar et al.
(2016, CommNet); Das et al. (2019, TarMAC); Singh, Jain, and Sukhbaatar
(2019, learning when to communicate).

### 2.4 Social influence vs counterfactual usefulness

Jaques et al. (2019) reward causal influence: roughly, the mutual
information or KL divergence between the receiver's action
distribution with and without the sender's message. Influence means
the message changed what the receiver did.

The communication-critic line (e.g. multi-agent counterfactual
communication learning, MACC) goes one step further: the sender is
credited only when the message improves the receiver's expected
return, using a counterfactual baseline in the COMA style:

```text
A^i(s, a) = Q(s, a) − Σ_{a'^i} π^i(a'^i | τ^i) · Q(s, (a^{−i}, a'^i))
```

Read plainly: the value of what I did minus the value of what would
have happened had I acted by default while everyone else held fixed.
For communication, replace "action" with "message" and condition on
the receiver's subsequent return.

This is the exact correction the proposal needs. Influence
(`do(m)` moves the receiver's behaviour) and usefulness
(`do(m)` raises the receiver's objective) are different estimands.
Rewarding the first breeds what the proposal calls "tiny digital
politicians": persuasive, behaviour-moving, performance-neutral
messages. The textbook error is Goodhart on a proxy: once influence is
the target, it stops measuring usefulness.

Primary sources: Jaques et al. (2019, ICML); Foerster et al. (2018,
COMA); Du et al. (2024, MACC / communication critic).

### 2.5 Knowledge distillation, peer teaching, mutual learning

Hinton, Vinyals, and Dean (2015): a student trains on a blend of hard
targets and the teacher's softened outputs:

```text
L = (1−α)·CE(y, p_s) + α·τ²·KL(p_t^τ ‖ p_s^τ)
```

Deep mutual learning (Zhang et al. 2018) removes the fixed teacher:
peers teach each other with KL agreement terms. Born-again networks
(Furlanello et al. 2018) show students can surpass teachers by
re-training on their outputs. Textbook cautions: distillation transfers
dark knowledge (relative class similarities / function shape), not
facts; capacity mismatch, teacher error, and temperature schedule all
move the result; a matched self-training control is required before
claiming transfer added anything beyond extra gradient steps.

BrainOS already honours this: see audit §4.

Primary sources: Hinton, Vinyals, and Dean (2015); Zhang et al.
(2018); Furlanello et al. (2018).

### 2.6 Reputation, indirect reciprocity, mechanism design

Reputation is a state variable estimating future usefulness from past
behaviour (image scoring, EigenTrust-style propagation in peer
systems). Indirect reciprocity (Nowak and Sigmund 1998) shows
cooperation can stabilise when helping is observed and remembered, but
only under narrow conditions (sufficient observation probability,
stern discriminating strategies). Mechanism design inverts the
problem: given a desired equilibrium, what rules and prices produce
it. Vickrey–Clarke–Groves pricing, congestion pricing, and
proportional-share markets all charge agents their externality so that
truthful, non-flooding behaviour is individually rational.

Two textbook warnings apply directly:

- Reputation is manipulable (Sybil attacks, ballot stuffing,
  reciprocal praise). Pairwise mutual feedback without an independent
  auditor is the minimal collusion circuit.
- Markets need a conserved numeraire and a neutral accountant.
  Minting compute from praise breaks conservation and converts the
  economy into inflation.

Primary sources: Nowak and Sigmund (1998); Resnick et al. (2000,
reputation systems); Nisan and Ronen (1999, algorithmic mechanism
design); Friedman and Madden (2008, P2P pricing).

### 2.7 Information theory: conditional value, redundancy, synergy

Mutual information `I(X; Y)` measures dependence, not usefulness.
What the proposal calls novelty is conditional mutual information:

```text
I(M_i ; Y | X_j, M_{−i}) — what the message adds given everything
else the receiver already holds.
```

Partial Information Decomposition (Williams and Beer 2010) splits
joint information into redundant, unique, and synergistic atoms.
Interaction information `I(X1; X2; Y) = I(X1,X2; Y) − I(X1;Y) −
I(X2;Y)` is positive for synergy, negative for redundancy. The
information bottleneck (Tishby, Pereira, and Bialek 1999) trades
compression against predictive sufficiency: keep the bits about `X`
that predict `Y`, discard the rest. Textbook point: a reliable source
can carry zero conditional information (pure redundancy), and two
individually useless sources can jointly determine the target (pure
synergy, e.g. XOR / product structure).

Primary sources: Shannon (1948); Tishby, Pereira, and Bialek (1999);
Williams and Beer (2010).

### 2.8 Evolutionary game theory and preferential attachment

Replicator dynamics `dx_i/dt = x_i(f_i − f̄)`; evolutionarily stable
strategy (ESS); public-goods games with free riding, punishment, and
costly signalling (Zahavi). Preferential attachment
(Barabási and Albert 1999): new links attach with probability
proportional to existing degree, `Π(k_i) = k_i / Σ_j k_j`, yielding
scale-free degree distributions and the Matthew effect. Competitive
exclusion (Gause): two strategies competing for one limiting resource
cannot coexist indefinitely; coexistence needs niche differentiation
(regimes, input regions, failure modes).

These are the mathematical homes of the proposal's §§6–7 worries:
monopoly, inflation, collusion, flooding, dependence. They are not new
failure modes; they are the default outcomes of naive rich-get-richer
allocation, and the cures (fitness with diminishing returns, explicit
exploration floors, niche-conditioned valuation, audit against an
independent objective) are also textbook.

Primary sources: Maynard Smith (1982); Barabási and Albert (1999);
Nowak (2006).

### 2.9 Dynamic graphs and contextual valuation

Textbook homes: temporal / dynamic graph learning, contextual bandits
(valuation conditioned on observable context), and graph attention
(edge weight as a learned function of endpoint states). The proposal's
relevance/context property is contextual valuation:
`v_{i→j}(s)` — the value of listening to `i` in regime or state `s`.
BrainOS already has the seed of this in per-regime probes; see audit.

## 3. Audit: what BrainOS already has, in these terms

| Proposal concept | BrainOS counterpart | Location | Fit / gap |
| --- | --- | --- | --- |
| Consultation edge, receiver learns residual | `EdgeAdapter`: `m = a·z+b`, consumed as `y_j = f(x)+w·m`; receiver never imitates | [edges.py](../../src/brainos/ecology/edges.py) | Fit. The residual form already enforces the consultation-vs-imitation distinction the literature recommends |
| Causal gate (true beats shuffled) | `gate_decision` / `gate_verdict`: must beat no-edge baseline AND shuffled control by absolute+relative margin, optional stale-message control | [gating.py](../../src/brainos/ecology/gating.py) | Fit for inference assistance. It is an associational control (destroys content, keeps statistics), not a full interventional `do(m)` or a performance-counterfactual; §5 keeps this distinction |
| Contribution credit | `marginal_gain(V_with, V_without)`; `voi_net(evsi, cost)` | [valuation.py](../../src/brainos/ecology/valuation.py) | Fit in form. Callers currently supply probe MSE as `V`; intent-level `V` is the open M1 problem (doc 28), not a solved input |
| Gain ledgers | `GainPerCost` (mean gain per flop) beside binary `ThompsonSunlight` (probability of any gain) | [valuation.py](../../src/brainos/ecology/valuation.py) | Fit. The two-ledgers design already separates "how often helpful" from "how much per flop," i.e. two of the proposal's relationship properties |
| Sunlight allocation | Contention sampling over marginal usefulness; canopy prior for unobserved arms; deadline-preserving losers | [scheduler.py](../../src/brainos/ecology/scheduler.py) | Partial. Allocation is by usefulness evidence with an exploration floor — the anti-monopoly device — but valuation is per-cell, not per-edge or per-context |
| Lifecycle / contribution-aware retention | `assess()` records net gain with transfer cost; dorm archives before unscheduling; retire only from dormant | [lifecycle.py](../../src/brainos/ecology/lifecycle.py) | Fit for the conservation rule: feedback is evidence written to the same ledger the allocator reads, but allocation draws from governed budgets; nothing mints compute |
| Peer teaching | `Forest.teach()`: blended-target distillation with matched self-training control; wins only by beating pre-weights AND control | [forest.py](../../src/brainos/ecology/forest.py) | Fit, conditionally passed under asymmetric histories (E4: 14/20 taught, mean developmental index ~0.22; symmetric control correctly reports control). Teacher selection (best held-probe) and α schedule unevaluated |
| Developmental complementarity | `developmental_index` (fraction of oracle gap closed by teaching, measured solo at scoring) | [complement.py](../../src/brainos/ecology/complement.py) | Fit for persistent transfer vs transient assistance: scoring is solo, so consultation-at-test cannot inflate it |
| Routing vs compositional vs developmental | `complementarity_index` vs `compositional_index` vs `developmental_index` kept as three quantities | [complement.py](../../src/brainos/ecology/complement.py) | Fit. Directly honours the redundancy/synergy split of §2.7: routing cannot see joint features, composition can, development persists |
| Discovery bounds | `DISCOVERY_PER_CYCLE`, `RETIRE_STREAK`, stable `edge_seed` | [topology.py](../../src/brainos/ecology/topology.py) | Partial. Bounds exist; there is no contextual or value-guided proposal policy yet — discovery is enumerated, not directed |
| Cost conservation | Reserve-before-compute (`spending` context), measurement budget separated and reported, charge-refusal rollback | [development.py](../../src/brainos/kernel/development.py), [forest.py](../../src/brainos/ecology/forest.py) | Fit. This is the conserved-numeraire requirement of §2.6, already enforced |
| Recipient model `c_j` | Absent | — | Gap. No edge or cell currently models what the recipient knows; sender policy is `(a, b)` plus receiver-side `w`, not `π_i(x_i, c_j)` |
| Relationship as multi-property state | Edge snapshot carries `(a, b, w, version, state, flops, sends, evidence, dormant_streak, born_cycle)` | [edges.py](../../src/brainos/ecology/edges.py) | Partial. Several proposal properties exist under other names (evidence≈reliability history, flops/sends≈cost basis, dormant_streak≈recency), but utility, novelty, and relevance are not separately estimated per edge |
| Contextual valuation | `regime_probe`, `deploy_choice(regime)` | [forest.py](../../src/brainos/ecology/forest.py) | Seed only. Regime-conditioned selection exists at deploy time; per-edge per-regime value does not |
| Authority separation | Operation-bound permits; developmental code mints nothing | [authority.py](../../src/brainos/kernel/authority.py), [lifecycle.py](../../src/brainos/ecology/lifecycle.py) | Fit. Influence/usefulness and authority are already separate planes; keep it |

Net: BrainOS already implements the honest parts of the proposal
(counterfactual-flavoured gating, matched teaching controls,
gain-per-cost ledgers, conserved budgets, authority separation) and
lacks the speculative parts (recipient models, learned sender
policies, per-edge contextual value, directed discovery). That is the
correct ordering for a research track.

## 4. The ten questions, answered in textbook terms

1. Influence vs marginal usefulness. Influence is `E[Y | do(m)] −
   E[Y | do(m₀)]` on the receiver's behaviour; usefulness is the same
   contrast on the objective `J`, net of cost: `E[J | do(m)] −
   E[J | do(m₀)] − λC`. Estimate the second, never the first alone.
   BrainOS's gate currently estimates a performance contrast against
   shuffled content, which controls for statistics but not for the
   receiver's adaptation path — closer to usefulness than to raw
   influence, but not the full counterfactual.
2. Local vs global objective. Recipient improvement `ΔJ_j` and system
   improvement `ΔJ_global` differ whenever the receiver's probe is
   misaligned with intent (doc 22 evidence: local-gain-driven
   development, never intent-directed). The textbook fix is a global
   value function with per-agent counterfactual baselines (COMA), not
   summing local praise. Until intent-level `V` exists (the M1
   `V(m|s,g)` design target), every `r_{i→j}` is denominated in probe
   units and must be labelled as such.
3. Transient assistance vs persistent transfer. Inference help
   (consultation at scoring time) vs learning help (better solo
   weights after contact). BrainOS already separates them by
   construction: edges consult at scoring, `teach()` scores solo.
   Any future relational credit must keep the two scoring protocols
   apart or the numbers are uninterpretable.
4. Learned sender policies. `π_i(m | x_i, c_j)`: what, when, to whom,
   in what representation, with a cost of sending. Requires the
   recipient model `c_j`, a "send nothing" action (with its own
   value), and pricing of channel use. No such policy object exists
   today; `(a, b)` is a fixed affine map, not a policy.
5. Delayed multi-hop credit. Standard temporal credit assignment with
   traces: `Δ ∝ M(t)·e(t)` generalises to chains by propagating
   eligibility across hops, at the price of variance compounding per
   hop. Textbook expectation: exact multi-hop counterfactuals
   (re-running chains with one message replaced) are the gold
   standard and are exponentially expensive in chain length; TD-style
   bootstrapped approximations are cheaper and biased. Name which is
   being used before reporting any number.
6. Complementary (synergistic) contributions. Individually useless,
   jointly decisive pairs are synergy in the PID sense
   (`I(X1,X2;Y) > I(X1;Y)+I(X2;Y)`). Marginal per-edge valuation
   prices each at ~zero and prunes both — the XOR/product trap doc 17
   already documents for routing. The cure is joint valuation
   (compositional index, joint ablations), priced higher because the
   subset lattice is combinatorial.
7. Monopoly, collusion, flooding, dependence. Preferential
   attachment, reciprocal-praise equilibria, tragedy of the commons
   on shared attention, and learned helplessness (receiver
   de-skilling when the sender is always present). Each has a
   textbook countermeasure: diminishing-returns fitness, independent
   auditors (shuffled/stale controls already; held-out intent probes
   eventually), congestion pricing on sends, and solo-scored retention
   checks (already the `teach()` rule; extend to edges by periodic
   solo revalidation, which revalidation partly does).
8. Specialisation without assigned roles. Possible under niche
   differentiation (regimes, input regions, error types), not under a
   single global ranking — competitive exclusion says one ranking
   yields one winner. The per-regime probe apparatus is the niche
   axis already instrumented; specialisation claims must be stated
   per-niche with the generalist as the null.
9. Local vs counterfactual feedback computation. Local Hebbian-style
   signals are cheap and blind to value; counterfactual evaluation
   (replace/shuffle/remove the message, re-score) is honest and
   priced. BrainOS's current position — cheap local training, priced
   counterfactual-ish gating — is the standard compromise. The
   proposal's `r_{i→j}` as written requires the expensive branch;
   budget it as measurement, never as free.
10. Conserving incentives without confusing reputation and authority.
    Already the architecture: reputation-like state (gains, evidence,
    streaks) informs allocation; permits authorise operations; budgets
    conserve flops. The invariant to preserve verbatim: no feedback
    path mints budget, creates permits, or edits authority. Feedback
    writes evidence; the governed allocator moves resources.

## 5. Competing hypotheses and counterexamples

- H1 (rich-get-richer dominates): any usefulness-weighted allocation
  without an exploration floor or diminishing returns collapses to
  one hub. Null: per-regime floors preserve diversity. Decider:
  degree distribution and per-regime best-source entropy over time.
- H2 (influence ≠ usefulness confusion): senders optimise
  behaviour-change, receivers lose probe performance while edge
  traffic rises. Null: counterfactual-priced feedback keeps traffic
  correlated with probe gain. Decider: joint plot of send volume vs
  `developmental_index`.
- H3 (redundancy flood): reliable-but-redundant sources outcompete
  rare-but-decisive ones under marginal valuation. Null: conditional
  (residual-given-others) valuation preserves the rare source.
  Decider: leave-one-source-out vs leave-one-out-conditional scores.
- H4 (collusive praise): fixed pairs inflate each other's evidence
  without probe improvement. Null: shuffled/stale controls plus
  third-party (held-regime) auditing catch it. Decider: inject a
  colluding pair in simulation; check the gate rejects while pairwise
  praise rises.
- H5 (dependence): receivers scored with consultation lose solo
  competence. Null: periodic solo revalidation detects and prices it.
  Decider: solo-vs-assisted probe gap tracked per edge over blocks.
- H6 (no recipient model needed): fixed affine messages plus
  receiver-side adaptation capture all observed teaching gain.
  This is the standing champion — E4's wins used no `c_j` at all.
  Any `π_i(x_i, c_j)` proposal must beat it at matched flops.

## 6. Minimal falsifiable experiments (no new mechanisms in this track)

Each follows the E4 matched-control pattern: candidate vs control at
equal flops, scored under the protocol that matches the claim
(assisted for consultation, solo for transfer), journaled, QUAL-style
separation of measure and qualify.

1. Influence-vs-usefulness dissociation: fix a sender, train one
   receiver to maximise behaviour-change (message-conditional action
   shift) and one to maximise probe gain at matched flops. Predict:
   high influence with ~zero `developmental_index` in the first arm.
   Falsifies "influence implies usefulness" with one plot.
2. Redundancy trap: two senders carry the same signal, one carries a
   rare decisive feature. Marginal per-edge valuation vs conditional
   valuation at matched budgets. Predict: marginal keeps a redundant
   edge and drops the rare one; conditional does the reverse.
3. Collusion probe: hardcode mutual-praise pairs (high send volume,
   no content) and verify the shuffled/stale gate rejects them while
   a naive volume or correlation rule would promote. Regression guard
   for any future feedback rule.
4. Solo-revalidation gap: track assisted-minus-solo probe per active
   edge over blocks. Predict: some high-gate edges show growing gaps
   (dependence). Decides whether revalidation must score solo.
5. Teacher-selection ablation: best-probe vs random vs
   least-correlated-error teacher at matched flops under asymmetric
   histories. E4 left selection unevaluated; this closes it before
   any sender-policy work.
6. Synergy check: product-structure control (doc 17's limit) under
   joint vs marginal valuation. Predict: marginal ~0, joint >0.
   Decides whether per-edge credit is sufficient in principle.

## 7. What not to build yet

No `π_i(x_i, c_j)` sender policy, no per-edge multi-property state
beyond current snapshots, no recipient modelling, no feedback-minted
budgets, no directed discovery, no authority-adjacent reputation.
Each awaits its experiment in §6 and the intent-level value function
from the M1 line (doc 28). The track's output is evidence and
derivations, not mechanisms.

## 8. Primary references (entry points, not exhaustive)

Hebb (1949); Shannon (1948); Bliss and Lomo (1973); Maynard Smith
(1982); Bienenstock, Cooper, and Munro (1982); Markram et al. (1997);
Bi and Poo (1998); Nowak and Sigmund (1998); Nisan and Ronen (1999);
Tishby, Pereira, and Bialek (1999); Barabási and Albert (1999);
Resnick et al. (2000); Nowak (2006); Turrigiano (2008); Williams and
Beer (2010); Hinton, Vinyals, and Dean (2015); Foerster et al. (2016,
RIAL/DIAL); Frémaux and Gerstner (2016); Sukhbaatar et al. (2016);
Schultz, Dayan, and Montague (1997, prediction-error foundations);
Izhikevich (2007); Foerster et al. (2018, COMA); Gerstner et al.
(2018); Zhang et al. (2018 (mutual learning)); Jaques et al. (2019);
Furlanello et al. (2018 (born-again)); Du et al. (2024, MACC).

## 9. Preservation note

Minimal-origin hypothesis (doc 23) and the V(m|s,g) selector (docs
22/28) are untouched: this track supplies candidate terms and
counterfactual discipline for future `ΔJ` estimators, not a parallel
allocation system. STATUS stays as-is; this is background research,
not active focus.
