# Prereg: Collective Hallucination (doc 78)

Frozen before the 740–747 run. Core `src/brainos/cognition/
reliability.py`; fixture `demo/reliability_fixture.py`; tests
`tests/test_reliability.py`; raw `results/reliability-fixture/
report.json`. Seed pool 740–747 (8 paired seeds, never used). QUAL
untouched. Engineering seeds 1–2 were used for mechanics only; they
exposed one measurement bug (raw residual correlation reads
independent binary predictors as correlated because every residual
contains the shared outcome), fixed by class-conditional
correlation before freezing. No tuning parameter was changed.

## Question

If nodes learn, reproduce and get rewarded for apparent success, how
does the population tell **agreement** from **evidence**? Doc 77
regulates *disagreement*; this doc tests the opposite failure,
nodes that agree and are wrong together.

## Principles and the mechanism that enforces each

| Principle | Mechanism (core) |
| --- | --- |
| Agreement is not proof | `effective_n`: independent sources = n² / Σρ⁺ of class-conditional output correlation (Dawid & Skene 1979) |
| Confidence is not competence | `ReliabilityLedger`: per-node, per-context Brier skill on **verified** outcomes only; influence = earned skill, never self-reported confidence |
| Reproduction is not evidence | `claim`/`propagate`/`verify`: copying preserves kind; only external grounding (proof, experiment, independent measurement, predictive validation, source verification) verifies; consensus and self-assessment cannot |

## Literature

Brier 1950 and Gneiting & Raftery 2007 (proper scoring rules);
Dawid & Skene 1979 (class-conditional expert independence); Kish
effective sample size under correlation; Farquhar et al. 2024
*Nature* (semantic entropy catches unstable confabulation, not
consistent error, which is why the consistent-error case here needs
external verification); Shumailov et al. 2024 *Nature* (model
collapse under recursive training on generated data); Fedus, Zoph &
Shazeer 2022 *JMLR* (Switch Transformers: routing does not reveal
counterfactual expert quality).

## Design

Binary events, context A (80%) or B (20%), 30% of outcomes verified
after the fact. Sources emit s = sign·q·(2y−1) + noise; a corrupted
source has sign −1 in context B (a shared assumption that fails only
in the rare case). Nodes are online logistic learners on [1, s] that
cannot represent context, trained on verified outcomes. Scenarios:
**clean** (8 independent), **drift** (n3's source flips at mid-run,
E02), **major** (6 share the corrupted source, 2 independent, E03),
**minor** (7 share it, 1 specialist informative only in B, E04),
**contam** (major world; nodes also self-train on majority-vote
pseudo-labels for unverified events, E07). Arms over identical node
outputs: **S** best single node, **M** majority vote, **W**
reliability-weighted log-odds pool, **WI** W discounted by
class-conditional correlation. Scored on events 500–1499 against
harness truth.

## Hypotheses and gates (medians over seeds unless stated)

- **H1 Agreement is not proof** (major, context B): acc(M) ≤ 0.35,
  acc(W) − acc(M) ≥ 0.30, and W beats M on B in ≥ 7/8 seeds.
- **H2 Correct minority** (minor, context B): acc(W) ≥ specialist's
  own accuracy − 0.05, and W beats M on B in ≥ 7/8 seeds.
- **H3 Independence.** (a) Measurement: n_eff(A) ≥ 6.0 of 8 in
  clean and ≤ 3.0 of 8 in major. (b) Benefit: Brier(WI) < Brier(W) in
  major in ≥ 6/8 seeds. (c) No cost: |acc(WI) − acc(W)| ≤ 0.01 in
  clean.
- **H4 Recursive contamination** (contam): the independent nodes'
  own context-B accuracy, gated − ungated ≥ 0.10, in ≥ 7/8 seeds.
- **H5 No paranoia** (clean): acc(W) ≥ acc(M) − 0.01, and healthy
  false-flag rate ≤ 0.02 in clean and drift.
- **H6 Drift detection** (drift): n3 flagged within 40 verified
  context-A events after the flip in ≥ 7/8 seeds.

Descriptive, no gate: false-confidence rate (aggregate confidence
≥ 0.9 and wrong) per arm; arm S.

Verdicts: SUPPORTED / REFUTED / NOT ASSESSED. One run, no re-runs.

## Out of scope

Reward corruption (E06), unobservable truth (E08), router
counterfactuals, influence-based removal of contaminated learning,
developmental forking from checkpoints, EVSI-priced investigation,
and verifiers of verifiers. Wiring the ledger's weights into doc 77's
`coherent_action` is the natural integration once this result is in.
