# Endogenous Epistemic Development: first environment

Status: experimental environment and engineering controls; no emergence claim.

The existing cyber Observatory supplies campaign names, a task catalogue and
training targets. It remains a controlled benchmark. The new environment asks
whether useful acquisition policies can be learned from observations and the
consequences of primitive operations, without handing the learner cause labels
or research responsibilities.

## Design contract

`demo/discovery/` contains a persistent simulated estate and a separate agent
interface. A finite kernel budget and an explicit operation allowlist govern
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
This is an explicit discrete-time approximation, not a latency model.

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
