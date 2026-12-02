# Endogenous Epistemic Development: first environment

Status: experimental environment and engineering controls; no emergence claim.

The existing cyber Observatory supplies campaign names, a task catalogue and
training targets. It remains a controlled benchmark. The new environment asks
whether useful acquisition policies can be learned from observations and the
consequences of primitive operations, without handing the learner cause labels
or research responsibilities.

## Design contract

Reusable mechanisms live in `src/brainos`: `cognition/acquisition.py` learns
source and conditional action values over arbitrary observations and utility;
`capabilities/primitives.py` registers, validates, meters and journals arbitrary
operator-authorized operations. Neither module imports the demo or knows about
cybersecurity, endpoints, incidents or service availability.

`demo/discovery/` supplies the persistent simulated estate and thin adapters:
domain-specific observations, prices, target selection and actuator mechanics.
A finite kernel budget and an explicit operation allowlist govern
search, reading records, endpoint queries, network inspection, storing and
comparing observations, requesting observations, and interventions. No network
connector or real operation is available. Source identifiers and numerical
measurements are opaque. Hidden drivers belong to the simulator; the learner
receives only receipts and observable consequences. Its authorized purpose is
to maintain service while paying acquisition and intervention costs.

Entities and unresolved incidents persist between decisions. Exogenous arrivals
are generated independently of policy randomness, enabling matched-seed
controls. Read operations do not advance world time; their price includes a
fixed synthetic acquisition cost. One intervention or wait completes a tick.
This is an explicit discrete-time approximation, not a latency model. Costs are
synthetic operation units with an explicit utility conversion. Learner compute
and governance runtime are not yet priced into that synthetic currency.

The first positive-control world has one informative source among distractors.
It is intentionally learnable: the source reports an opaque numerical channel
related to hidden state. This is engineered observability, not a demonstration
that useful representations or arbitrary research methods emerge.

One generic tabular learner starts without source/action preferences. It learns
source selection and conditional action values from service outcomes. Acquisition
and actuation costs use an explicit conversion to utility units. Its empirical
query scores are end-to-end returns; they are **not** unbiased estimates of the
full counterfactual value-of-information equation. A no-information learner and
a random-acquisition control supply comparisons. Counts and action values can
be saved and reloaded; this is consolidated procedural memory, not cell fission.

## Acceptance and verification

- Same seed and operations reproduce public observations and consequences.
- Hidden driver labels, source usefulness, seeds and expected optimal actions
  never appear in the agent interface or operation journal.
- Invalid, unauthorized or unaffordable requests cannot change world state.
- Every acquisition and intervention is charged and journaled through the
  existing kernel governance primitive; the finite budget audit balances.
- Interventions have observable effects; extra records alone earn no reward.
- A saved learner retains its counts and decision values on reload.
- Source contracts are tested without importing the demo, including a separate
  laboratory capability and domain-free instrument/action choices.
- The unattended runner reports raw results and seed/step configuration for
  learned, no-information and random controls. A smoke run is engineering
  evidence only. No threshold is retroactively made into a scientific gate.

## Next research slices

Measure acquisition advantage on development seeds, freeze the learner and
protocol, then evaluate fresh seeds. Add source changes and misleading evidence,
multi-step investigations, uncertainty calibration and domain transfer. Integrate
ResearchService only after request values and outcome credit have an observable
contract. Add learned representations and research-method composition before
claiming problem discovery. Population development requires matched controls
for specialization, consolidation and retirement; none is prescribed here.

## Alternatives and risks

Extending CyberSeasons would retain supplied campaign tasks and blur the new
question. Replacing Forest would disturb the existing benchmark. A separate
environment using the same kernel preserves both. A large language model policy
would add pretrained knowledge and confound the birth condition, so the first
control uses a small transparent learner. Selection bias, hand-engineered
observability and synthetic utility limit any conclusions. There is no claim
of autonomous cybersecurity competence or a new established scientific field.

## Run

```powershell
py demo/epistemic_development.py --steps 250 --seeds 7101 7102 7103
py -m unittest discover -s tests -p test_acquisition.py -v
py -m unittest discover -s tests -p test_discovery.py -v
```

Each run creates a new directory under `results/epistemic-development/` with
raw decision traces, kernel journals, reusable policy snapshots and a summary.
The original Observatory and its live database are not opened by this runner.

## Engineering observations (2026-12-01)

The source split passed 9 source-only acquisition/capability tests, 9 estate
integration tests and 6 existing governance tests. Ruff passed for the new
source modules, demo adapters, runner and tests. A matched control run used
seeds 7101/7102/7103, 250 decisions per arm, capacity 10,000 synthetic units
per arm and conversion 0.1 utility per unit. All nine budget audits balanced;
all 2,250 public decision traces matched the pre-extraction implementation.
Artifacts: `results/epistemic-development/engineering-003/`.

Mean service utility after operation costs was 19.0624 for learned acquisition,
9.9189 for random acquisition and 5.7880 without extra information. These three
development seeds are exploratory engineering cases, not held-out evidence.
The positive control shows that source selection can exploit the engineered
informative channel; it does not establish research-method invention, emergent
specialization, domain transfer, or the general VOI formulation.
