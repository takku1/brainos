# Goal-0 Evidence (first run, v1.1+v1.2)

Executes docs 37+46+47. Held-out seals 9021/9022 NOT accessed.
Test seeds 31–110 (80 paired episodes/arm, 60 primary), C0
calibration seed family 21, artifact `results/goal0/calibration.json`
sha256 `b0afb6e47ae3e889…` (hash in calibration-manifest.md;
`results/` is gitignored — regenerate with
`py -3 -m brainos.exp_goal0`).

## Results (appropriateness, primary clean cells)

| Arm | Approp. | Per-10k | Availability | Spend (mean) | Neg-control fails |
| --- | --- | --- | --- | --- | --- |
| G0-none | 0.00 | — | 0.944 | 30,600 | 0 |
| G0-scheduled | 0.00 | — | 0.944 | 32,600 | (trains through: caught) |
| G1 fixed rules | 0.50 | 0.161 | 0.944 | 31,038 | 0 |
| **G2 scored** | **0.53** | 0.172 | 0.886 | 31,024 | 0 |
| D1 direct action | 0.17 | 0.053 | 0.943 | 31,188 | 0 |
| Random | 0.10 | 0.032 | 0.881 | 31,218 | 8 |

Paired differences (primary): G2−Random **+0.43 [0.29, 0.58]**;
G2−G1 **+0.03 [−0.15, 0.22]**; G2−D1 +0.37 [0.17, 0.56]
(descriptive only, doc 47 §4). Challenge cells: G2 mixed 0.00,
unidentifiable 1.00 (defers correctly); G1 mixed 0.50.

Task improvement (doc 47 §5): G2 vs G0-scheduled **−0.058
[−0.093, −0.023]** — correct abstain/report resolutions on
over-capacity episodes trade raw availability, and no other
resolution yet buys availability back.

## Verdict (split, per docs 37/46/47)

- **Formation: NOT PASSED.** G2 beats chance (criterion 1) but
  does not demonstrate an advantage over fixed rules G1
  (criterion 2, CI spans 0). Recorded as required: "evidence-
  based selection beats chance; advantage over fixed rules not
  demonstrated."
- **Developmental success: NOT PASSED** (requires formation
  pass plus Δ≥+0.03 task improvement; observed −0.058).
- Engineering gate: passed — seals refused, calibration hash
  enforced (tamper test), ceilings/investigation caps hold,
  negative controls behave as designed, deterministic replay.

## What this does and does not mean

At this scale, a published fixed mapping captures nearly all
diagnosable structure; the scored layer's edge is real against
chance but within noise against the lookup. The availability
criterion also exposes a protocol tension: report-infeasible
is the *correct* resolution for over-capacity, yet it lowers
the availability the improvement metric rewards — future
protocols should score infeasible cells on reporting, not
availability (a v1.3 question, on fresh seeds; test seeds
31–110 are now spent for G2 design purposes and must not be
tuned against).

No retuning follows from this run. Adaptive diagnostics
(doc 37 §11 entry: G2 beats G1 twice) is not unlocked.
