# Developer Guide

## Setup

```powershell
py -3 -m pip install -e . --no-build-isolation
py -3 -m unittest discover -s tests -v
```

Python ≥3.12, stdlib only. No torch, no network, no arbitrary-code
execution in the kernel. If `python` resolves to the Microsoft
Store shim on Windows, use `py -3` everywhere (as above).

## Test map (`tests/`, selected areas)

| Area | Files | Guards |
| --- | --- | --- |
| Kernel | `test_kernel`, `test_transactions`, `test_runtime`, `test_numeric_state` | Conservation, rollback-keeps-spend, journal integrity |
| Ecology | `test_forest`, `test_growth`, `test_edges`, `test_lifecycle`, `test_reclaim`, `test_reconcile` | Gates, growth-on-value, lifecycle transitions |
| Latent alignment | `test_latent`, `test_latent_properties` | SVD reconstruction, orthogonality, input ownership, affine maps and standalone fixture controls (doc 105) |
| Slices | `test_1bc`, `test_1br`, `test_adne`, `test_compose`, `test_dynamic`, `test_teach` | Frozen-protocol mechanics (not verdicts) |
| Intent/demo | `test_intent0`, `test_intent01`, `test_demo_config`, `test_observatory_http`, `test_observatory_intent` | Permit/budget gating, held-out trains nothing, HTTP surface |
| Failure semantics | (in kernel suites) | Refusals, unbatched teach/growth, live cap re-reads |

Run the touched area's files before the full suite; run the full
suite before calling any change done. A failing existing test is a
contract to satisfy, not an obstacle to skip.

## Adding an experiment (the only supported workflow)

1. **Write the prereg first.** Arms, environments, seed pools,
   gates, stop rule, cost accounting. Number it next in sequence.
   The moment it is agreed, it is frozen — including by you.
2. **Add the runner** as `src/brainos/exp*.py` (or `demo/` if it is
   demo-only by design, and say why in the docstring). The runner
   cites its prereg and refuses sealed seeds for training.
3. **Add tests for mechanics**, not for the hoped-for verdict:
   gates fire both ways, refusals roll back, budgets conserve.
4. **Run on MEASURE/TRAIN only.** Write results to a new
   `results/<slice>/` directory.
5. **Write the evidence doc** with deploy-first numbers, oracle
   labeled as a bound, and negative results in place.
6. **Update in the same change:** [00 Index](00-index.md),
   [41 Results catalog](41-results-catalog.md),
   [12 Implementation matrix](12-implementation-matrix.md) if a
   milestone moved, and [STATUS](../STATUS.md).

Skipping step 1 is how unverifiable claims happen. The repo's
history (1B → 1B-R repair) is the worked example of why.

## Changing existing code

For an implementation baseline, start from a clean tracked checkout and
run `tools/preserve_baseline.py --out results/<unique-baseline-name>`.
Optional `--live-db demo/.observatory/live.db` and
`--checkpoint demo/.observatory/checkpoints/latest.json` capture a SQLite
online backup and an independent checkpoint. The output path must be new
and under `results/`. This preserves evidence; it does not certify a
whole-organism checkpoint cut. M0/M1 usage and limits are in
[116](116-m0-m1-contract-repairs.md).

- Kernel changes need a conservation/authority test that fails
  without them. Ecology changes need a gate or control that could
  have produced a negative verdict.
- New mechanisms go behind an experimental flag and never
  contaminate frozen comparisons (doc 12 standing rule).
- Performance work (batching, indexing) must prove the scientific
  budget is unchanged: same FLOPs, bit-identical evidence where
  the protocol demands it (see the transaction-batching entry in
  STATUS — 16.86 s → 2.69 s with Intent-0 evidence bit-identical).
- Store hygiene: reclaim is explicit-only; journal rows are
  append-only. Do not add inline deletion anywhere.

## Opt-in continuation and compatibility work

[121](121-migration-phase-execution.md) records the qualified profiles and
remaining migration gates. Use `app.continuation.Continuation` only with an
explicit single-writer owner set, controlled clock and trusted restore
factories. Register environment and policy state alongside execution/population
state. Capture to a new directory and restore a verified copied database using
its existing budget identity. Legacy Observatory JSON remains an import path.

`metadata_transition` is for reversible bookkeeping, not computation. Paid
Activities use the explicit `bind_jobs()` checkpoint hook with durable competence
snapshots. Interrupted attempts settle once as unknown and must not be replayed
automatically. Add crash probes whenever an owner joins that boundary.

Use Proposal schema 2 explicitly for new compatibility consumers; preserve
legacy callers. Artifact producer completion is not independent scientific
qualification. Typed payload owners retain their validity and retention rules.
Focused checks are `tests.test_continuation`, `tests.test_compatibility_contracts`
and `tests.test_cognitive_slice`; the last is an engineering pilot, not a
qualification benchmark.

## Documentation lifecycle

- New doc → `docs/current/NN-*.md` + index row + STATUS if state
  changed. (Standing rule: after ~10 significant file changes,
  ask whether STATUS needs an update — this overhaul counts.)
- Pivot → archive the superseded set to
  `docs/archive/YYYY-MM-DD-<reason>/`, update STATUS, write the
  replacement current docs. Do not edit archived or frozen files.
- Contradiction between STATUS and code → flag it in STATUS in
  the same change that discovers it; code is the source of truth
  for behavior, STATUS for intent, frozen docs for protocols.

## Git hygiene

- `demo/.observatory/checkpoints/latest.json` churns by design;
  leave it out of unrelated commits.
- `results/**/*.db` are audit artifacts: commit deliberately or
  not at all, never as a side effect.
- Model payloads are external assets, never tracked (README rule;
  `Z:\brainos-old` is the read-only 1.x archive, never imported).
