# 150: observations to research, retained competence and functional learning

2026-12-05. Implements the first live slice of doc 149 under ADR 0027. Existing
Observatory UI and spawning gates are retained. Integration evidence is added
after execution; design intent below is not a result.

## Research and mechanism selection

Canonical problem: select affordable experiments under uncertainty, retain
verified reusable results, and let measured functional demand determine
allocation. Comparable mechanisms occur in developmental robotics (goal
exploration), active learning (disagreement-reducing queries), program synthesis
(counterexample-guided refinement), and query planners (cost-aware work choice).
The local Cannibalize vault had no relevant verified exploration implementation.

- [IMGEP, Forestier et al., JMLR 2022](https://www.jmlr.org/papers/v23/21-0808.html):
  self-generated goals, progress-sensitive selection and reuse of experiments
  across goals. Use these principles through existing owners; generating more
  environmental IDs alone does not implement them.
- [Autotelic agents survey, Colas et al.](https://arxiv.org/abs/2012.09830):
  representing goals, generating them and prioritizing them are different
  problems. This slice derives constrained questions and functional signatures;
  it does not invent unrestricted semantic goal spaces.
- [Curiosity in Hindsight, ICML 2023](https://proceedings.mlr.press/v202/jarrett23a.html):
  prediction error can trap exploration in stochastic distractions. Raw
  surprise/novelty is not credited as useful learning. Record unsupported work,
  prevent repeated identical research, and measure retained outcome gains.
- [Explauto's progress sampler](https://github.com/flowersteam/explauto/blob/cc5be30eb805562362a88287be8f2d8ced4b5899/explauto/interest_model/discrete_progress.py):
  inspected rolling competence histories and an exploration probability.
  Reject a dependency/port: old NumPy/SciPy architecture, supplied partitions,
  and no BrainOS governance integration. No donor code is copied.
- [CyberBattleSim observation contract](https://github.com/microsoft/CyberBattleSim/blob/main/cyberbattle/_env/cyberbattle_env.py):
  inspected discovered-node observations separated from private environment
  state. Useful comparison for observation boundaries; reject importing its
  fixed attack vocabulary, attacker policies or Gym/graph stack. MIT headers
  observed; no donor code is copied. BrainOS has no declared host SPDX license,
  so this is mechanism research, not an approved code transplant.

## What the diversity number means

`Readouts.cycle_core` computes variance across sigmoid input-mask gains
(`TinyNet.gains`), including variation within each cell. It is not behavioral
diversity, functional competence diversity, representation distance, or proof
that cells are identical. Keep the number and expose its basis; use metered
held-out task performance to describe functional differentiation.

## Implementation contract

The live bridge uses one existing FrameworkServices ResearchService queue and
KnowledgeBase. Learning state is held by Activities bindings; live weights stay
in Forest. Research requests contain observed provenance, purpose, requester,
pressure and explicit unknown value. Results create more questions without a
new incident. Functional contexts are registered only after receipt-backed
acquisition and are grouped across components by observed rule structure.
Training uses acquired probe outcomes, including procedurally solved cases;
role audits use a separate split. Unsupported representations remain explicit
deficiencies. Role descriptions are derived from the supported function, not
chosen from threat categories or used to control spawning.

Initial evidence remains bounded by the generated write-validation estate and
S6 representations. Real cybersecurity language and realistic operational
outcomes remain separate environment/qualification work. No specializations or
advantages are promised merely because the mechanism is integrated.

## Implemented path and controls

The `--domain-research` opt-in is checkpointed, so later plain
`py demo/observatory_server.py` restarts preserve it. Legacy checkpoints remain
off until explicitly enabled. The original web assets and structural thresholds
are unchanged. Successful stage working states remain in Activities bindings;
a small Store pointer links stages without changing ForestCell parameters.
Intermediate terminal Activities are reclaimed after retention; the final
proposal and paid observation/computation receipts remain available.

The live path observes simulated write attempts and separately scores retained
decisions, including abstentions and harmful/legitimate decision errors. A
contradiction or observed revision change invalidates affected knowledge and
produces a reactive/maintenance question. Unknown properties and research
references can produce epistemic/relational questions before an incident.
This does not implement all proposed motivational sources or a learned goal
representation. The same request mechanism is available to current descendants;
requester availability and completed binding ownership are checked.

Training/audit splits are keyed by observable input, independent of labels and
component identities. Identical encoded inputs cannot move from audit to
training when several components consolidate into one functional context.
Domain role audits require at least eight distinct audit inputs and examples
from both classes. A measured neural description is tied to its Forest
competence version; subsequent weight changes require revalidation. Procedural
research descriptions are explicitly labeled as procedural, not neural
specialist qualification. No security-profession or threat-name list is used.

## Frozen bounded pilot

Protocol: `experiments/LIVE_DOMAIN_PROTOCOL.json`, written before evaluation.
Three fresh seeds (2301-2303), 80 cycles per arm, one initial cell, identical
8M initial training capacity and 350K/cycle authorized income. This is equal
resource ceilings, not equal realized spend. The off policy abstains without
retained competence; it is not a strong ordinary learner or random-agenda arm.

| Seed | Arm | Retained | Correct / wrong / abstained (384 cases) | Charged training FLOPs |
| --- | --- | --- | --- | --- |
| 2301 | off | 0 | 0 / 0 / 384 | 3,662,326 |
| 2301 | on | 3 | 48 / 0 / 336 | 5,500,201 |
| 2302 | off | 0 | 0 / 0 / 384 | 3,702,917 |
| 2302 | on | 3 | 48 / 0 / 336 | 5,806,116 |
| 2303 | off | 0 | 0 / 0 / 384 | 3,556,343 |
| 2303 | on | 3 | 48 / 0 / 336 | 5,180,145 |

All six instances had balanced training pools and no engine fault. Each on arm
created three functional rehearsal contexts, with 12-13 observed components.
All 13 operational event decisions in each short on run still abstained. No
operational-purpose improvement follows from this pilot. The result establishes
bounded retained coverage and integrated execution, not the full O1 comparative
gate, free compute, semantic discovery, or the benefit of more cells. Per-case
outcomes and protocol are in `results/live-domain-pilot.json` and
`results/live-domain-pilot/*/evaluation.json` (117.062 seconds).

## Trust-boundary check

Inline security review scope: observed data -> research stages -> knowledge ->
training examples -> role readout. No new dependency, network connector,
arbitrary SQL or executable expression binding is added.

- `DomainLearning.receipt` checks completed status, owner, funding identity,
  target, view and matching result before an observation can support learning.
- `accept` checks the originating goal, actual worker binding/intention,
  proposal status and scope. Training labels are reconstructed from paid probe
  receipts; duplicate evidence and substituted labels are refused.
- `AcquisitionStage` does numerical work in a separate paid governed job,
  with the outer Activity revalidating the Forest-owned version. It returns
  binding working state, never new neural parameters.
- The evaluator's oracle is not registered as a learner operation. Learners
  receive only governed observations; model agreement does not establish truth.
- Unsupported acquisition or funding refusal cannot establish competence.
  Names are pure projections, not routing, authority or spawning inputs.
- This is a trusted local Python composition, not a hostile-code sandbox.
  Real connectors and unrestricted semantic interpretations remain out of scope.

## Recovery evidence

Abrupt exits after inner encounter computation and after inner proposal
computation both recovered to the saved cut, then retained exactly one
acquisition with no running orphan job or outstanding hold. Training conservation
audits passed. The interrupted tails contained 123 and 478 journal events.
This exposed and repaired a real startup-order issue: a temporary Runtime must
not rebind durable Instruments before recovery restores the saved budgets.
Evidence: `results/live-domain-recovery.json`; this is two discriminating
interruption cases, not an exhaustive sweep.

The actual script also failed without a test-provided root import path. Adding
the checkout root to the entry point fixed it; a permanent subprocess test
removes PYTHONPATH, enables acquisition and verifies that the original HTML is
served byte-for-byte. No UI replacement is involved.
