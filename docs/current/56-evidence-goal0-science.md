# Goal-0 Scientific Evidence (fresh streams 200–279, frozen manifest doc 55)

Executes docs 37+46+47 under the doc-55 freeze. 80 paired
episodes/arm (60 primary), calibration sha256
`f4aaf13e…` (generator `43d0d8a2…`, enforced at load).
Seals 9021/9022 untouched. No protocol change after first
fresh access; analysis is the frozen `exp_goal0_science`
procedure.

## Headline (primary, n=60/arm)

| Arm | Approp. | Approp/10k | Availability | Spend (mean) | Neg-control fails |
| --- | --- | --- | --- | --- | --- |
| G0-none | 0.167 | 0.054 | 0.863 | 30,600 | 0 |
| G0-scheduled | 0.167 | 0.041 | 0.956 | 40,600 | 0 |
| G1 fixed rules | 0.450 | 0.144 | 0.935 | 31,177 | 0 |
| **G2 scored** | **0.750** | 0.240 | 0.920 | 31,301 | 0 |
| D1 (descriptive) | 0.167 | 0.054 | 0.955 | 30,903 | 0 |
| Random | 0.300 | 0.097 | 0.947 | 30,916 | 0 |

Paired differences (95% CI): G2−G1 **+0.30 [0.17, 0.43]**;
G2−Random **+0.45 [0.31, 0.59]**; G2−D1 +0.58 [0.46, 0.71]
(descriptive only). Task improvement G2 vs G0-scheduled:
**−0.035 [−0.049, −0.021]**. Spend ≡ kernel spend on all
640 rows; zero ceiling overages. W sensitivity (G2):
1250 → 0.733, 2500 → 0.750, 5000 → 0.733 — no flip.

## Verdict (doc 47 §5, three-valued)

- Formation: **PASS** (both paired CIs exclude 0;
  negative controls clean).
- Developmental success: **NOT PASSED** (requires
  task improvement ≥ +0.03; observed −0.035).
- Overall: **formation-only**. Correct objectives do not
  yet buy availability: abstain/report resolutions trade
  raw availability, and no other resolution buys it back.

## Strata (G2 / G1 appropriateness)

quiet 1.0/1.0 · noise 0.5/0.7 · shift 0.0/0.0 ·
spiky 1.0/0.0 · over-capacity 1.0/1.0 · wrong-model
1.0/0.0 · mixed 0.2/0.2 · unidentifiable 1.0/1.0.

G2's margin comes from spiky (headroom) and wrong-model
(contain) via posterior+V; G1's Table A has no row mapping
high-error shortfall to headroom (protocol observation,
mapping unchanged). Shift scores 0 for all arms: EWMA
absorbs +25 within the confirmation window, so no
train-indicating evidence exists at decision — the frozen
mapping scores the episode, not counterfactual need
(symmetric across arms; paired comparison unbiased).
Train was never selected by any arm: the candidate path is
unit-verified but unexercised in closed loop here.

Separated measures: explanation correctness G2 0.575 vs
G1 0.338 (belief revision works); resolution success
(non-degradation vs matched reference) G1 0.667 vs G2
0.511 — G1 intervenes less often and more conservatively.

## Reading

Evidence-driven diagnosis beats fixed rules and chance at
matched spend, with clean controls and a stable (W-flat)
verdict. It does not yet improve the task metric: the
improvement the protocol demands (availability) is lowered
by the very resolutions correctness requires
(report/abstain), and no resolution recovers it. The next
question is scorer-side — whether availability is the right
improvement metric when infeasibility is correctly reported —
not another mechanism. Preserved as a formation-only
finding; no retuning follows (fresh seeds 200–279 now spent
for Goal-0 design).
