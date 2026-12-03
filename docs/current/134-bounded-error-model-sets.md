# 134 Bounded-error model sets (S3)

Status: implemented, opt-in; focused engineering gate passed. Family and
representation decision: [ADR 0013](../adr/0013-exact-bounded-error-model-tracking.md).

`cognition/modelset.py:ModelSet` retains a finite family of scalar affine
dynamics with continuous latent states, symmetric process/measurement bounds
and versioned affine observation configurations. Initial ambiguity and reachable
states are exact finite unions of closed intervals. Each update propagates
the previous feasible set before intersecting measurement bounds. Thus one
complete trajectory must explain the entire current-regime history. Interval
gaps are preserved; no grid, per-sample reset, prior or invented probability
is used. Exact rational arithmetic preserves boundary inclusions.

The S2 adapter selects explicit trusted probabilistic kernels by matching
candidate id/version. The caller still supplies beliefs separately. An empty
set reaches S2 as `inconsistent-model-set`, never a safety certificate. Empty
sets cannot silently repopulate. An explicit regime cut records a reason,
retains earlier evidence and resets to the declared initial family.

Snapshot state is JSON-safe. Restore replays history against matching trusted
setup before adopting any state and checks exact JSON types. Adversarial tests
initially showed Python equality accepting `True` as integer 1 in a regime
or rational endpoint. The regression failed in both cases before the fix and
passes with type-exact replay comparison. Invalid observations/configurations
do not partially prune candidates.

Eleven model-set tests pass, including 100 generated histories checked against
independent complete trajectory enumeration. Combined S3/S2 run: 25 tests.
The full current focused bundle including the Semantic Contracts prototype: 45 tests passed
in 2.870 seconds. The integration regression passed 859 tests in 263.814
seconds; the later additional Semantic Contracts tests passed in the focused bundle.

```powershell
.venv\Scripts\python.exe -m unittest tests.test_modelset tests.test_viability -q
```

This is exact for the declared scalar affine family. Nonlinear/vector models,
uncertain coefficients, unbounded disturbances and model adequacy are not
established. There is no live Observatory wiring or DB rebuild. S4 remains
the next AEOD slice, now held behind the owner's Semantic Contracts standalone-first review.
