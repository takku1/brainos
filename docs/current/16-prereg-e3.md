# Slice E3 Preregistration: Learned Composition

Status: PREREGISTERED. Frozen before execution. Does not alter 1B-C
(which stays FAILED as run) or any frozen protocol.

## Hypothesis

A compositional interface J(x, m) = w·m + b0 + SUM v_k·x_k·m captures
task-relevant interaction between receiver inputs and messages that
additive consult (w·m) and label-blind routing cannot. Bilinear is
the weakest form with a direct learning signal for multiplicative
structure; it cannot represent general nonlinearity, which bounds
the claim.

## Conditions (full views; limitation stated)

All nets see all four inputs. Under full views a solo net can in
principle learn anything, so this tests learning speed and
interface value at matched compute — NOT the masked-view
representation-exchange case, which needs consult-view semantics
the harness does not yet have. That is registered follow-up work.

Environments: product (routing provably useless, composition
decisive) and overlap (weak consult gains already observed).

## Arms (n=6, hidden=6 unless noted, 12 cycles, 4 replicates)

- F0: no edges, no consult. Solo-learning baseline.
- F-E: additive learned consult (1B recipe). Routing+mixing baseline.
- F-C: compositional joint interfaces (E3, experimental flag).
- F-P: no edges, hidden=7. Capacity control (approximate; exact
  interface parameter totals reported per arm).

Matched compute: same CAP, same cycles, same seeds. Interface
parameter counts reported (additive 3/edge; joint 4+n_in/edge).
Total consumed flops compared as spent, not as budgets.

## Metrics (MEASURE pools 501/502 only; QUAL 903/904 sealed)

deploy_global (the joint deployable), best_solo, oracle_bound,
complementarity_index (routing framing) AND compositional_index
with joint_mse = F-C deploy (same formula, joint deployable),
mean signed/sq corr, active/dormant, removals, stale, Herfindahl,
spent_train, spent_measure, interface + net parameter totals,
paired F-C vs F-E deploy differences per replicate.

## Decision rule (same four gates, applied to F-C vs F0)

compidx ≥ 0.10 on ≥2 replicates; deploy margin ≥ 0.01 with negative
paired mean; total cost ratio ≤ 1.5×; retained edges keep removal
and stale deltas > 0. Overlap already showed weak consult gains;
the question is whether composition clears bars additive consult
could not. Product is the decisive control either way.

## Stop rule

Run all arms, analyze on MEASURE, write evidence, STOP. No teaching,
no growth arms, no masked views. Negative result preserves the
bilinear head as implemented-but-uncertified and sends the
representation-exchange question back to design.
