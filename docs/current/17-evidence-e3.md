# Slice E3 Evidence: Learned Composition (developmental)

Executes `16-prereg-e3.md`. QUAL 903/904 NOT executed. MEASURE pools
only (501/502). Four init replicates (21/77/133/7), n=6, 12 cycles,
full input views. Run through `Runtime.open_forest` (carved training
budgets), per the integrated-path requirement.

## Mechanism status (unit-verified, not the claim)

The bilinear joint head J(x, m) = w·m + b0 + SUM v_k·x_k·m learns a
product mapping in isolation (consult loss 0.11 → <0.02), breaks
correctly under shuffled messages, round-trips through snapshots,
and gates through the standard promotion path with metered,
per-parameter flop accounting (additive 3/edge; joint 4+n_in/edge).
Shuffle sensitivity confirms the pairing — not the message alone —
carries the information.

## Results (deploy MSE; compidx = compositional capture vs F0 bounds)

product: F0 0.1210 · F-E 0.1209 · F-C 0.1172 · F-P 0.1190 (means)
overlap: F0 0.0889 · F-E 0.0804 · F-C 0.0864 · F-P 0.0826 (means)

F-C compositional_index per replicate: product max 0.029 (rest ≤0);
overlap max 0.068 (rest ≤0.014). F-C/F0 cost ratio ≈ 3.1× (product)
and ≈ 2.7× (overlap) in training spend at comparable interface
counts (active joint edges 7–12).

## Gate verdict: FAIL on all four counts

1. Compositional capture ≥ 0.10 on ≥2 replicates: best single
   replicate 0.068. FAIL.
2. Deploy margin ≥ 0.01 with negative paired mean: best paired
   mean −0.0038 (product). FAIL.
3. Total cost ratio ≤ 1.5×: ≈ 3×. FAIL.
4. Retained edges with positive removal/stale deltas: PASS where
   retained (gating works; the utility is just small).

## Reading

The mechanism is real and the experiment is fair — and composition
still does not buy deployable performance under full views. With
every input visible to every net, receivers learn directly and the
joint interface adds parameters without adding information neither
side could already reach. This is the same boundary 1B-R found for
additive consult, extended: the binding constraint is not the
combination operator, it is who gets to see what.

The decisive test remains masked-view representation exchange, where
solo nets provably cannot learn the target and the message must
carry sender-side information rather than sender-side guesses. That
requires consult-view semantics the harness does not yet have, and
is registered follow-up work — not a reinterpretation of this
result. Do not tune the joint head to chase this table.

## Stop point

No teaching, no growth arms, no masked views were run. QUAL stays
sealed. The bilinear head remains implemented-but-uncertified.
