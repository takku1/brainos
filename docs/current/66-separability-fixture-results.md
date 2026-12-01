# Separability Fixture Results (doc 66; was 57)

Fixture: demo/separability_fixture.py; raw:
results/separability-fixture/report.json. Families
(homogeneous / partial / separable / entangled) x resources
(scarce hidden3, ample hidden10), 4 paired seeds, arms:
A solo generalist, S prescribed specialists (positive-control
reference), B identical population, D information masks,
E assigned training allocation (blank cells, full view).

## Verdicts (solve-this discipline)

- "Specialization can pay": **SUPPORTED**. S beats A decisively
  in separable (0.103 vs 0.243 scarce; 0.033 vs 0.241 ample)
  and partial+ample (0.035 vs 0.083). The environment is a
  valid positive control.
- Pre-registered prediction "specialists win ONLY separable +
  scarce": **REFUTED**. The advantage is as large with ample
  capacity. The binding mechanism is training INTERFERENCE in
  one net alternating between two functions, not capacity
  scarcity. Resource pressure is a second axis, not the gate.
- "Blank cells acquire useful differentiation from persistent
  asymmetric training": **SUPPORTED as externally induced**.
  E matches/beats the prescribed specialists in separable
  (0.084 scarce, 0.030 ample) with D 0.030–0.055 vs identical
  population's 0.002–0.005 — with FULL information access.
  Training diet, not information masking, did the work.
- Information masks (D): help only relative to identical in
  separable (0.14–0.15 vs 0.22–0.24), never beat E/S, and are
  catastrophic in homogeneous (0.22 vs 0.05). Masking handicaps
  generalists exactly as the critique predicted.
- Homogeneous: specialists lose under scarcity (split data,
  0.105 vs 0.053) and tie ample. Entangled: all arms ~0.24 —
  nobody acquires cross-family interaction competence under
  this training regime; specialization correctly does not pay.

## Interpretation

Differentiation of FUNCTION followed differentiation of
LEARNING OPPORTUNITY (which requirements a cell repeatedly
trains on), separable from information access. That is the
functional-niche mechanism, externally assigned here: it
establishes an enabling condition, not autonomous niche
formation. The autonomous version — cells selecting their own
training allocation by measured usefulness/learning progress
(doc 64 formulations) — is now the justified next hypothesis,
because its externally assigned counterpart demonstrably works
and its absence demonstrably fails (arm B).

Phase reading: generalism wins homogeneous/entangled;
specialization wins separable/partial regardless of resource
tier, with magnitude set by interference. A full separability
continuum x budget phase diagram remains future work; the four
corners are now measured. All negative findings preserved
(docs 51/65); live instance, Goal-0, and Gate C untouched.
