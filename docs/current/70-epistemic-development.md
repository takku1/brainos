# Demand-Driven Epistemic Development (doc 70)

Core: `src/brainos/cognition/epistemic.py` (domain-free).
Demo: `demo/research_fixture.py` (cyber). Tests:
`tests/test_epistemic.py`. Raw: `results/research-fixture/report.json`.

## Concept

Knowledge acquisition as a service to the organism. Some component
acquires information the others cannot cheaply obtain; validated
results become institutional knowledge; research intensity is
regulated by what further investigation is still worth. The
organism "graduates" when the substrate answers most questions and
learning progress flattens, and "goes back to school" when outcomes
contradict what it knows. Working BrainOS term, not an established
mechanism.

## Core design (generalized; no scenario knowledge)

- **KnowledgeBase** (substrate): validated entries with provenance,
  corroboration (no duplicates), use/utility ledger, persisted in
  the kernel store. Per-domain **epochs**: a detected change bumps
  the epoch so entries stop answering; history is never deleted.
- **ResearchService** (capability):
  - retrieval first (governed, cheap), coalescing of identical
    pending questions (one investigation serves every waiter);
  - value of information (Russell & Wefald 1991; Lieder & Griffiths
    2017): research only when `c_d·E[ΔU]·waiters − C_research −
    C_maint > 0`, with `c_d` the domain's learned calibration of
    requesters' gain estimates (realized/expected);
  - learning-progress-regulated intensity (Oudeyer et al. 2007;
    Gottlieb et al. 2013): drive = max(miss fraction, normalized
    learning progress, backlog); intensity floors, never zero;
  - change detection from knowledge USERS' outcomes only; on a
    contradiction the domain is invalidated and its calibration and
    cost estimate reset (they were learned in the old world);
  - diagnosis (queueing): `divide` on persistent unique backlog or
    ρ>1 with few duplicates, `consolidate` when overload is driven
    by duplicates, `reduce` when idle and flat, `reactivate` after
    an invalidation. Diagnosis only; WHEN to add/retire researchers
    is caller policy, and both are governed.
  - three directions: reactive, strategic, exploratory (exploratory
    only from leftover capacity). Subscribers of a domain receive
    `knowledge-updated` notifications (research drives development).
- Governance: permit → hold(cap) → execute → charge(actual) →
  release remainder → journal; a failed investigation charges its
  cap; unfunded research stops the cycle cleanly.

## Cyber fixture

8 analyst cells rotate across 5 techniques; each sees 8 confirmed
incidents per cycle. Research = sandbox detonation (120 labeled
samples, 1,200 flops). Cells study delivered intel (12 epochs,
charged). Ransomware mutates at cycle 24. 3 seeds (700–702).

| Arm | early | stable | post | ransomware post | research spend | hits/asks |
|---|---|---|---|---|---|---|
| N none | 0.356 | 0.220 | 0.210 | 0.196 | 0 | – |
| R0 always, no retention | 0.254 | 0.152 | 0.155 | 0.135 | 90k | 0/515 |
| K substrate, no gate | 0.228 | 0.138 | 0.160 | 0.128 | 13k | 366/450 |
| E full | 0.229 | 0.140 | 0.160 | 0.128 | 13k | 359/452 |
| E0 full, no change detection | 0.229 | 0.140 | 0.213 | 0.494 | 7k | 399/463 |

## Verdicts against pre-registered predictions

- P1 research beats none: **SUPPORTED** (0.140 vs 0.220 stable).
- P2 retention matches R0 at far lower spend: **SUPPORTED** (13k vs
  90k, slightly better error: retrieval is immediate, research
  queues).
- P3 VOI gate saves spend vs K: **NOT SUPPORTED here** (13k = 13k;
  8 declines in 3 seeds). Nearly every question in this scenario is
  worth asking; the gate's value is untested, not refuted. Unit
  test pins that it does decline low-value questions.
- P4 intensity graduates then rises after the change: **PARTIAL**.
  Decline 1.0 → ~0.4 by cycle ~15–20 in all seeds, unscheduled.
  The post-mutation rise is real but small and not specific: change
  detection also fires 3–4 false invalidations per seed on
  unmutated techniques (8-sample error noise), each costing one
  re-investigation.
- P5 change detection rescues stale knowledge: **SUPPORTED**
  (ransomware post 0.128 vs 0.494; stale intel is worse than none).
- Research population: divides 1→2 under the opening burst in all
  seeds; no retirement in the final run (one retirement appeared in
  an earlier, pre-fix run). Not a sustained-overload test.

## Found and fixed during the run

- Change detection judged by non-users (cells newly rotated onto a
  technique) produced 16 false invalidations per seed; now only
  knowledge users report outcomes.
- Stale-era calibration vetoed re-research after a real change
  (E ransomware 0.191 vs K 0.128); invalidation now resets the
  domain's calibration and cost estimate (E then matched K).

## Open

- Lower change-detection false positives (more samples per report,
  or a sequential test such as CUSUM/SPRT) and calibrate it on
  separate seeds.
- A scenario with genuinely low-value questions to test P3.
- Sustained-overload scenario for division; transactive memory
  (who-knows-what routing) is not implemented.
- Observatory integration (live demo) not done; the fixture is
  isolated like docs 66–67.

## Addendum: corrected core (doc 71 C0)

An external review found five honesty problems in the service
(first-slot attribution, accept-by-default verification,
corroboration without payload/source checks, linear benefit
across consumers, low-value questions declined before demand
could accumulate). All five were fixed in core (see doc 71) and
the unchanged fixture was rerun into
`results/research-fixture-c0/` (original raw output untouched):

| Arm | stable | ransomware post | research spend |
|---|---|---|---|
| K | 0.138 | 0.128 | 13k |
| E (corrected) | 0.140 | 0.130 | 14k |
| E0 (corrected) | 0.140 | 0.494 | 7k |

Verdicts above are unchanged. Clarification of scope: the
"research population" is capacity slots sharing one investigation
capability, not independently developing research cells; division
here means throughput, not specialization (doc 71, Track C1).
