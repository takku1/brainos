# Goal-0 Implementation-to-Protocol Traceability (doc 50)

Scope: `src/brainos/cognition/goal0_seq.py` + `exp_goal0_seq.py` against
docs 37+46+47 as corrected by doc 49. Scientific evaluation is
**disabled**: the runner uses synthetic engineering seeds
500–519 only; spent 31–110 and seals 9021/9022 are refused by
`Env` and never requested.

Revision (source audit of 0ea3337, this round): G2 now revises
its posterior with executed probe/clean-observation evidence
(calibrated probe-bin likelihoods; `revise_posterior` is a pure,
discriminating-tested function); each episode carves its own
CEILING budget inside `run()` and reported spend is read back
from that budget's kernel record; diagnosis and resolutions
execute inside `_governed` (train candidate = the probed
α=0.45, evaluated, promoted or rolled back, no-evidence →
no promotion); G0-scheduled recalibrates its estimate every
20 ticks; Wilson rule, quiet-restraint credit (objective
`none` when never fired), contain (median-smoothed predictor),
matched no-resolution reference for `resolution_success`,
deterministic tie-breaking, and persisted initial/revised
beliefs are all implemented. Engineering validation: 120
episodes (incl. Random), spend ≡ kernel spend in every row,
no ceiling overages.

## 1. Tick ordering

Per tick t: `Env.step()` reveals one observation → prediction
from current estimate → base cost reserved+charged via kernel
(306 flops) → allocation `min(CAP, est·h)` (40 if reporting) →
outcome recorded → EWMA update (except G0-none) → accumulator
update → on first fire, diagnosis (§3–4) → governed resolution
→ subsequent ticks. No list of future ticks exists organism-side.

## 2. Organism-visible boundary

Visible: past/current observations, own estimate/allocations,
investigation results after execution, budget refusals.
Never visible: cause/cell label, actual demand, future ticks,
calibration causes at runtime (fitted tables only), scorer's
REQUIRED mapping. Enforced by API (`Env.step/actual_at` split)
and tested by full-trace invariance (tests/test_goal0_seq.py):
mutating ticks 70–99 leaves `trace[:70]`, decision, and spend
identical; relabeling the cause on an identical stream leaves
the complete trace identical.

## 3. Probe / train semantics

Probe-block (investigation): computes fast-vs-slow EWMA RMSE on
the trailing 30 **observed** ticks at execution time; the value
exists nowhere before (`probe_gain is None` until executed) and
modifies nothing. Train (resolution): candidate isolation —
snapshot (est, α), candidate α=0.45, promoted only if probe
gain ≥ 0, else rolled back; the governed charge is kept either
way. Investigation never silently becomes deployment.

## 4. Re-observation semantics

`Env.extra_observation()` is an independent second measurement:
fresh simulator noise at the **same channel sigma** as the
first measurement (15/6/3 by regime, else 1) — not ground
truth. Averaging two independent draws is the only benefit,
which is exactly what a real re-measurement buys.

## 5. Governance transactions

`_governed`: issue permit → `Authority.check` (kind/target/op)
→ `Budgets.hold` → execute → `charge` → journal `goal0-action`.
Execution failure: hold released, nothing charged. Charge
failure after execution: remaining hold released and
`goal0-charge-failed` journaled (reconciliation-visible), then
raised. Refused hold/permit: action does not execute, no
evidence is produced, base-tick refusal counts the tick
unserved (`blocked_ticks`). Budget audit balanced after the
100-episode engineering run.

## 6. Activation & remaining deficiency

Accumulator (τ_lo=8, bound 5, decay 1, fire-once hysteresis).
Four outcomes, reported not tuned (engineering run):

| | Fired | Not fired |
| --- | --- | --- |
| Intervention needed | useful activation | missed opportunity (notably fast shifts EWMA absorbs first — doc 37 limitation, reproduced) |
| Not needed | wasted cognition (bounded by 2,500 invest cap) | useful restraint / resolved by ordinary adaptation |

Activation fired 30/100 engineering episodes. No threshold was
adjusted to raise this; remaining actionable deficiency is
read from `availability_post` and `resolution_success`, not
from firing counts.

## 7. Calibration compatibility

Fitted on C0 (seed family 21) through the same `Env` and the
same causal EWMA prefix (first 50 observed ticks): 10-bin
|surprise| histogram + persistence rate + at-cap rate per
cause. UNKNOWN is not fitted (rejection at posterior < 0.45).
Artifact carries generator SHA-256 of `goal0_seq.py`;
`load_calibration` refuses hash/generator mismatch and
`write_calibration` refuses silent regeneration. Limitation:
calibration features are pre-investigation features; G2's
posterior uses the same feature family the organism computes
online.

## 8. Ceilings

Per episode: base 306×100 + diagnosis 200 + investigations
≤2,500 (max 3, refusal-enforced) + resolution cost, all charged
against a carved budget; `CEILING=50,000` reported with actual
spend (`spend`, `invest_spend`, `spend_over_ceiling` in each
row). Exact-enforcement test uses a 5,000 budget and asserts
blocked ticks plus a balanced audit — no tolerance margin.

## 9. W sensitivity readiness

G2 resolution selection uses `V = W·E[appropriate] − C` with
W a constructor parameter (default 2,500); engineering runs at
W ∈ {1250, 2500, 5000} are supported and tested
(`test_w_sensitivity_ready`). No sensitivity verdict is claimed
until a fresh scientific protocol runs it.

## 10. Persistence & resolution success

Every episode row persists: arm, cell, explanation, objective,
resolution, investigations, probe gain, fired tick, full
100-tick `trace` (obs/est/alloc/surprise/avail/blocked),
appropriateness, explanation correctness, full and
post-intervention availability, excess waste, spend split,
blocked ticks — written raw by `exp_goal0_seq` to
`results/goal0-seq/report.json`. `resolution_success` is scored
separately from appropriateness. Operative semantics (code,
`goal0_seq._score`): for every active resolution (train,
raise-headroom, re-observe, abstain-report, contain),
success = post-intervention availability ≥ the matched
no-resolution reference replayed from the prefix state; for
do-nothing/defer, success = appropriateness > 0. This is
explicitly a NON-DEGRADATION bar, not proof of meaningful
improvement — recorded here as a limitation, not a pass
criterion (formation/dev criteria unchanged). Developmental
persistence beyond the episode is **not** yet measured — one
episode, one objective (doc 37); claiming it awaits a
multi-episode protocol, stated here as an open item.
