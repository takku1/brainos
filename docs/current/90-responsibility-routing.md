# Responsibility Routing (doc 90)

Later correctness note (2026-12-05): [154](154-post-reboot-developmental-audit.md)
records a live pending-handoff reversal and its regression repair. Dedication
must protect the campaign being moved as well as the stuck trigger campaign;
an outgoing campaign awaiting verification cannot be moved again by dedication.
The live widening heuristic and routed training-floor limitations are audited
there separately from the historical engineering smoke below.

Status: IMPLEMENTED (core + live demo, on by default). Core:
`src/brainos/ecology/responsibility.py` (domain-free; the caller
supplies a WORLD with `live()` and `err(key, cell)`). Demo adapter:
`demo/observatory/responsibility.py` (Forest as the world). Tests:
`tests/test_devmemory.py` (router section), `tests/test_health.py`.

## Why

The live review (doc 76 follow-up, cycles 4643–4761) showed the
economics fixed (training 92% of compute) but insider (0.245) and
ransomware (0.200) flat and cells near-clones (diversity 0.005).
The scheduler chose trainees for every campaign, so every cell ate
the same diet. Docs 66, 75, 86 and 89 all found that differentiation
follows the training diet and that an organization pays when each
responsibility is owned by the cells trained on it (doc 89: at equal
compute, organization 0.229 vs monolith 0.355).

## Mechanism

Each campaign has owners; on its cycle only its owners train (Forest
already accepted an explicit trainee list, so the engine is
unchanged). Ownership changes by the cheapest catalogue operations
(doc 80), one move per rebalance, each verified on the campaign's
next visits and reverted if error rose by more than 5%:

| Move | Trigger | Effect |
|---|---|---|
| init | campaign has no owner | its current best cell |
| inherit | every owner left the population | best live cell |
| adopt | a cell owns nothing (newborn / idle) | co-owns the worst campaign |
| reassign | a non-owner beats all owners by ≥ 10% | it becomes the owner |
| dedicate (bud) | campaign stuck > 0.2 for 3 visits and its owner has other campaigns | owner KEEPS the stuck campaign; its other campaigns move to the least-loaded cell |
| grow | still stuck with a dedicated owner (2 checks) | +2 hidden units, governed (permit + charge) |

The first version of "dedicate" moved the stuck campaign to another
cell and made insider worse (0.245 → 0.282, engineering smoke): it
discarded the trained owner's progress on the hardest work. The bud
form keeps it and moves the easy work instead.

Replays are faithful (each cycle's trainee list is in the manifest);
routing state and its memory are checkpointed. In routing mode the
health check measures learning over the cycle's owners, not every
cell (a non-owner idling on another campaign's cycle is by design).

## Engineering smoke (not evidence)

160 cycles, two seeds, deployed error per campaign, last 60 cycles:

| Campaign | Seed 1001 baseline → routing | Seed 3001 baseline → routing |
|---|---|---|
| ransomware | 0.167 → 0.102 | 0.145 → 0.083 |
| phishing | 0.174 → 0.054 | 0.159 → 0.069 |
| insider | 0.245 → 0.224 | 0.232 → 0.226 |
| ddos | 0.043 → 0.032 | 0.056 → 0.050 |
| supply-chain | 0.038 → 0.046 | 0.040 → 0.042 |
| baseline | 0.024 → 0.024 | 0.017 → 0.012 |

Training spend fell to 39% on seed 1001 (fewer cells train per
cycle). Insider barely moved: it looks capacity- or representation-
limited, which is what the grow move now tests live. A confirmatory
test needs a prereg on fresh seeds.
