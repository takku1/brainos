# Slice-1b Evidence: Learned Interoperability (developmental only)

QUAL 903/904 NOT executed — no qual numbers exist in this file.
Analysis on MEASURE seeds (501, 502) only, per 06-prereg-1b §H.

## Replication of 1A (new seeds 21–23): CONFIRMED

Same ordering, same magnitude: F0 routed 0.1019 < C 0.1148.
Specialization splits present in every arm (e.g., C: n7/n5/n4/n2
across regimes). Concentration failure reproduced (shifted regime
worst for all). 1A was not a seed accident.

## Primary question: REFUTED for output-mixing consultation

- C 0.1148 vs C-E 0.1160: edges add nothing (slightly negative).
- F0 0.1019 vs F-E 0.1013: noise-level.
- F-R 0.1017 ≡ F-E: a random projection plus a learned interface
  weight matches fully learned edges. The mapping (a,b) contributes
  nothing; w soaks a tiny gain.
- F-P 0.0870 wins outright: at this scale the bottleneck is
  representational capacity, not missing information.

## Mechanism autopsy

- Gate too permissive: 16/16 promoted in every edge arm. True-vs-
  shuffled with a fitted w passes on epsilon gains. The gate needs
  a margin (e.g., true + margin < shuffled) or a capacity-matched
  baseline comparison, not a bare inequality.
- Population errors correlate 0.68–0.88: everyone errs identically,
  so consultation has nothing complementary to move. Homogenization
  did not occur either (F-E 0.825 vs F0 0.809) — nothing happened in
  either direction.
- Per-edge removal deltas are real but tiny (median 0.009, one
  negative of 16): evidence of weak causal information, not of
  useful cooperation.
- Communication is cheap (edge flops 80K vs 3M cell flops) — cost
  never justified blocking; uselessness did.

## What this means

Consultation (output mixing) ≠ composition (joint computation).
The forest shares predictions nobody needs because all nets already
err alike. The missing precondition is *complementary competence* —
which 1A showed exists across regimes (different best nets) but
consultation cannot exploit within a regime. Next mechanisms to
consider: validation-routed composition with teeth, receiver
adaptation, or joint training of edge + receiver (1C candidates —
not authorized, stated only).

## Stop point

No QUAL, no teaching, no joint adaptation, no topology discovery.
Gate redesign + mechanism choice need review first.
