# Goal-0 Scientific Readiness & Freeze Manifest (Track 1)

## 1. Comparator certification

Engineering-stream forensics (seeds 500–519, sequential
implementation) attributed G1's initial 0.188 to TWO causes:

(a) Fire-time diagnosis with pre-onset-dominated windows: the
accumulator fires on the first 5 suprathreshold ticks, when
trailing-30 windows contain mostly pre-cause history, so
probe_gain is None (no probe investigated), persist is low,
and Table A rows requiring post-window data (A4/A5/A6) cannot
evaluate → systematic defer. Fix: confirmation window —
decision at min(fire+30, tick 99), investigations selected
and executed with post-fire windows. G1 rose 0.188 → 0.50
with A5 transients and A2 infeasibility reports firing
correctly; no G1/G2 tuning involved (fixed rules + frozen
posterior machinery).

(b) Over-capacity never fired: the cause was applied from
tick 0, producing no discrepancy for a surprise-triggered
loop. The v1 table lists causes as per-episode *injections*
without pinning onset; tick-0 scaling made the cell
unwinnable by construction (all arms scored 0). Fix:
onset at tick 30 like every other cause. Over-capacity now
fires and both G1 and G2 report infeasibility (Wilson rule).

Remaining G1 behavior, certified: A1/A2/A3/A5/A6 rows
unit-pinned (tests/test_goal0_seq.py::test_g1_table_a_rows);
A4 implemented but never selected on engineering streams
— EWMA-0.2 absorbs +25 shifts within the confirmation
window, so probe_gain ≥ 0.10 never materializes. Train is
therefore never chosen by any arm here. Shift episodes score
0 symmetrically when adaptation pre-resolves them (frozen
REQUIRED mapping scores the episode, not counterfactual
need). The paired G2−G1 comparison is unbiased by this
(all arms face identical episodes); absolute rates are
conservative. D1 follows Table C order (unit-covered).

Table A has one genuine coverage gap (observation, not
deviation): no row maps high-error shortfall to headroom,
so G1 cannot select raise-headroom on spiky regimes while
G2 can via posterior+V. Reported as a protocol observation;
mapping unchanged.

## 2. Protocol fidelity checklist

Endpoints (appropriateness primary clean cells;
availability_full, waste, spend split secondary);
n=80 paired/arm (see §4 for seed substitution); clean vs
challenge strata; negative controls (quiet/no-train/report-
or-retire); G2>random AND G2>G1 paired CIs; D1 descriptive;
task improvement Δ≥+0.03; W∈{1250,2500,5000} sensitivity;
50k ceiling + spend reconciliation; paired McNemar design;
seed isolation; calibration integrity (hash+generator
enforced); raw trajectory persistence — all implemented in
`exp_goal0_science.py` + verified paths. `resolution_success`
is non-degradation vs matched reference (limitation stated,
not a pass criterion).

## 3. Clarifications frozen (no frozen text contradicted)

- Over-capacity onset tick 30 (injection semantics).
- Decision at fire+30 (Table A post-window rows evaluable).
- Table A thresholds: shortfall>0.5, probe_rmse<8.0,
  alternations≥6, persist>0.3, probe_gain≥0.10, posterior<0.45
  defer, D1 at-cap≥0.9+shortfall, Wilson 1−target+0.02.
- Clean-discrepancy evidence: calibrated 3-bin likelihoods
  (C0, same causal process); independence assumed+flagged.

## 4. Seed substitution (documented, power-preserving)

Doc 47 names seeds 31–110, but those streams were observed
through the retrospective implementation (doc 48/49) and are
spent for any Goal-0 design. Fresh seeds **200–279**
(10/cell × 8 cells = 80 episodes, 60 primary) preserve the
frozen n and ≈0.84 power exactly. No other goal0 stream has
touched 200–279 (verified: retrospective 31–110, engineering
500–519, C0 2100–2119, unit tests ≤512 outside 200–279).

## 5. Freeze manifest

- Code: this commit (goal0_seq.py + exp_goal0_science.py +
  tests; generator hash below).
- Calibration: `results/goal0-science/calibration/` —
  sha256 `f4aaf13e242460c962ccb692cd457537e774ea8d3ce4a3bedd8d87ab4dd1edf3`,
  generator `43d0d8a2f154cfdf` (must match runner's source
  or it refuses).
- Protocol: docs 37 + 46 + 47 + §§1–4 above.
- Analysis: paired diffs + 95% CIs, endpoints per §2,
  W-sensitivity, negative controls — as coded in
  `exp_goal0_science.main`, unchangeable post-freeze
  without a new commit (which would void this manifest).
- Verdict rule: formation pass iff G2>random AND G2>G1
  (paired CIs exclude 0) with clean negative controls;
  developmental success adds task improvement ≥0.03;
  W-flip → "W-sensitive, not a pass" (doc 47 §3).

## 6. Authorization statement

Comparator certified with stated limitations; protocol
fidelity verified; no unresolved deviation blocks the
comparison. Scientific execution authorized under this
manifest. Seals 9021/9022 remain untouched (not needed for
this round; test streams are fresh, not held-out).

## 7. Execution record (filled after the run)

- Code commit: `5d5ae6c` (this manifest + runner frozen there;
  no src change between push and execution).
- Calibration artifact re-verified at load (hash + generator
  match, else the runner refuses — it ran).
- Command: `main(Ws=(1250, 2500, 5000))`, 640 episodes,
  Python 3.12.10, stdlib only, `PYTHONPATH=src`.
- Other-track working-tree files (modified
  `complement.py`/`valuation.py`, untracked demo/tests) were
  present but are not imported by the science path
  (`goal0_seq` + `exp_goal0_science` import only authority,
  resources, store, contracts); results in doc 56.
- Fresh seeds 200–279 are now spent for Goal-0 design.
