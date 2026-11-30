# Slice-1a Evidence Report (first checkpoint)

Executed per docs/current/04-prereg.md. TRAIN seeds 11–13; QUAL
seeds 901–902 unsealed only at qualification. One amendment:
trajectories read on MEASURE seeds 501–502 (decisions never see
them). Single run — replication required before any strong claim.

## Verdicts

- H1 (learns ≥30% cut): SUPPORTED. Init 0.4366 → bests 0.11–0.12.
- H2 (async holds): SUPPORTED. 54 block-cycles, no deadlock, bounded
  queues; journal integrity covered by suite + emergence-test verify.
- H3 (F0 ≤ C at matched flops): SUPPORTED directionally. Routed
  0.0921 vs 0.1047; stationary best-solo 0.1149 vs 0.1236.
  Flops exactly matched (2,975,616 each). Single run.
- H4 (retention ≤1.2×): F0 SUPPORTED (1.06×), C SUPPORTED (1.0×),
  A REFUTED (1.39× — the monolith forgot regime 1).
- H5 (overhead ≤1.5× A): SUPPORTED. Flops to stationary-0.13:
  F0 1.98M vs A 3.54M (ratio 0.56). Development was cheaper here,
  not merely affordable.

## Emergence (measured, never rewarded)

- Specialization: different best nets per regime in both
  populations (C: net4/net2; F0: net0/net7). No views assigned.
- Complementarity: routed ensemble beats best solo in every arm
  (C 0.1047 vs 0.3730-stationary-solo-scale; F0 0.0921).
- Honest negatives: F0 loses g2-season to C (0.192 vs 0.126) —
  rho-concentration over-focuses; the shifted regime hurts all arms
  (0.41–0.56). Concentration/diversity is the open tradeoff.

## Stop point

Mechanisms 1–2 + metered budgets + promote-gate work end to end.
Next: mechanism 3 (learned edges) only after review. No HELD run.
Negative results preserved above; nothing tuned post-qualification.
