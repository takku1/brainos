# 100 Evidence: doc 99 gates D0 and D1 on the label-free Estate

Status: engineering evidence, 2026-12-02. No threshold was preregistered, so no
D1 pass is claimed. D0 is an interface gate and its checks are binary.

## What was built

- `src/brainos/cognition/concepts.py`: `ConceptRefiner`, domain-free concept
  records (members, version, provenance, parents, evidence) and held-out
  refinement. A split or merge is accepted only when held-out outcome MSE
  improves by more than `complexity_cost` per extra concept (doc 99 section 4).
  Taught concepts stay revisable; retired records keep their provenance.
- `AcquisitionLearner.forget_source`: drop a source's return estimate when its
  representation changes.
- `demo/discovery/development.py`: `DevelopmentalAgent`, one learner with two
  routes. Supplied tasks name endpoint, source and a taught rule; inquiries pick
  their own. Both use the same concept lookup, action values and outcome credit.
- `demo/discovery/gates.py`: the harness. The evaluator wraps the simulator's
  `query` to log hidden drivers for scoring and builds supplied tasks from
  simulator truth (operator role). Neither reaches the agent or the journal.

Fixed before any held-out run: 400 training ticks, 200 held-out ticks (later
time block), supplied task every 4th tick, complexity cost 0.25, refinement
every 25 steps. Results: `results/doc99-gates/{engineering,frozen,frozen-b}.json`.

## D0: one learner, supplied tasks and unlabeled inquiries

Passed on every run (5 engineering seeds, 40 frozen): both routes executed
through the same competence interface, every operation was charged through
kernel governance with balanced audits, and no hidden driver, useful-source
identity or code table appeared in the operation journal.

## D1: useful latent distinctions on held-out data

Metrics on the held-out time block of the informative source: adjusted Rand
index (ARI) of concept assignments against hidden drivers; held-out outcome MSE
against a one-concept representation; false splits of uninformative sources.

Frozen set A (seeds 9901-9920) was consumed by the first agent, which acted on
its own concepts:

| Arm | ARI | Beats coarse | False splits | Net/tick |
|---|---|---|---|---|
| Taught tasks + inquiry | 0.93 | 20/20 | 0.00 | 6.38 |
| Inquiry only | 0.67 | 12/20 | 0.11 | 3.68 |

Diagnosis on engineering seeds only: failures were acquisition, not
abstraction. Acting on a coarse concept hides the informative source's value,
so the learner abandons it before it can collect enough samples to split
(seed 7101: 4 held-out queries of the informative source). Re-valuing a source
after its representation changes helped little (ARI 0.69 to 0.75). Acting on
raw observations while inducing concepts alongside fixed acquisition (0.96).

Frozen set B (seeds 9921-9940), run once after that design choice:

| Arm | ARI | Beats coarse | False splits | Net/tick |
|---|---|---|---|---|
| Taught tasks + inquiry | 0.93 | 20/20 | 0.00 | 6.13 |
| **Raw acting, induced concepts** | **0.69** | **19/20** | **0.04** | **6.38** |
| Acting on own concepts (re-valued) | 0.72 | 14/20 | 0.08 | 4.91 |

## Reading

- Induced distinctions are useful: they beat the coarse representation on
  held-out outcomes in 19 of 20 fresh worlds, rarely split noise, and come
  without labels.
- Recovery of hidden structure is partial. Concepts often merge rarely sampled
  states (2 or 3 concepts for 4 drivers), because the target policy seldom
  visits healthy endpoints. That is the evidence the learner actually gathered.
- The taught arm is not discovery. It measures retention and revision of a
  supplied decomposition and is reported only as a reference.
- Engineering seeds overstated discovery (0.96 vs 0.69 ARI). Five seeds are too
  few to tune on.

## Consequences for D2-D6

- D3 cannot be shown in this Estate. With four observation values, raw tabular
  action values are already optimal, so concept-based acting cannot beat them.
  D3 needs an environment where raw contexts do not generalize: many
  observation values per latent state, compositions, or transfer between
  endpoints with different codes.
- D2 (refine/coarsen after controlled context changes) can run here next: swap
  the code table or the informative source mid-run and measure re-splitting and
  merging lag.
- Exploration that targets uncertain distinctions (value of information,
  learning progress) is the open fix for under-sampled states.
