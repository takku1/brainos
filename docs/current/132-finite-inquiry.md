# Finite inquiry valuation and AEOD conformance (S0/S1)

Status: implemented opt-in pure helper plus bounded engineering checks,
2026-12-03. Scope: doc 127 API 4.1 and slices S0/S1; tracked by doc 128
item 2.3. No Observatory caller, controller, authority, budget or default
selection policy is changed. S2-S9 remain outside this slice.

## Finite inquiry API

`src/brainos/cognition/inquiry.py:finite_probe_value` takes a normalized
finite hypothesis prior, a common-support observation likelihood for each
hypothesis, and a common downstream action set with finite utilities under
every hypothesis. Inquiry cost has declared utility units. The function
computes separate information bits, gross EVSI, and net EVSI minus cost.
It never adds information bits to task utility or reserves/dispatches work.

The result includes status, reason, unit, information_bits, evsi, net,
decision_set and best_prior_action. A known value is conditional on the
supplied models and utilities, not evidence of model adequacy or calibration.
The computation uses joint outcome/hypothesis masses instead of dividing
very small outcome probabilities. Zero-probability outcomes are skipped.
Probabilities must sum to one within absolute floating tolerance 1e-12;
only admitted rounding drift is normalized. Nonnegative-value cancellation
within 1e-12 relative utility scale is treated as zero. Arithmetic outside
finite range returns unknown rather than an invented score.

Unsupported conditions preserve explicit uncertainty:

| Condition | Status | Numeric IG/EVSI/net |
| --- | --- | --- |
| Complete normalized pure-observation problem | known | computed separately |
| State-changing/time-consuming observation | trajectory-comparison-required | None |
| Invalid normalization, support, missing utility, NaN, invalid cost/unit or flag | unknown | None |

The caller must assert the pure-observation assumption: unchanged physical
state, negligible elapsed time, and comparable downstream choices. This
helper cannot determine that assumption from its tables. Time-consuming or
state-changing probes require later full-trajectory comparison.

`as_proposal_valuation` builds the existing opt-in Proposal v2 valuation
block, checking it with the real `validate_proposal_v2`. Benefit is gross
EVSI; resources and conversion rates must represent inquiry cost exactly
once. Passing net benefit and subsequently charging resources would double
count. The helper cannot validate converted resource cost without the
caller's complete resource quantities. Horizon/risk/rates are checked by
the existing validator; it does not grant authority.

Unknown or trajectory-required values map to unknown valuation with a reason,
benefit=None and uncertainty=None. Known calculations use uncertainty=0 only
for exact arithmetic conditional on the supplied finite model, not empirical
certainty about the external world. Consumers must retain this distinction.

## Observed checks

`tests/test_inquiry.py` reproduces doc 120:

| Probe | Information bits | Gross EVSI | Net at cost 0.1 |
| --- | --- | --- | --- |
| Perfect but irrelevant | 1 | 0 | -0.1 |
| Perfect and decision-relevant | 1 | 0.5 | 0.4 |
| Hypothesis-independent sensor | 0 | 0 | -0.1 |

Hypothesis generates 100 finite problems with up to three hypotheses,
observations and actions, including zeros, singletons, negative utilities
and ties. For every problem, EVSI is compared with exhaustive enumeration
of all observation-contingent policies. Other properties check nonnegative
EVSI, the perfect-information upper bound, zero-information implications
and invariance to action/hypothesis relabeling. These are semantic properties
and an independent policy oracle, not copies of the posterior calculation.

Proposal integration checks known benefit 0.5 minus one 0.1 resource charge
equals 0.4, and unknown remains unknown through validation and proposal_net.
No runtime state or evidence is modified by either pure valuation function.

## S0 current-source conformance

`tests/test_doc122_conformance.py` checks:

1. Priced direct `governed()` sites in src declare failure expenditure,
   except explicitly zero-cap operations. AST coverage is for direct named
   calls and does not claim analysis of dynamically constructed aliases.
2. Fault injection after actual spawn/retire registry work leaves spend
   charged and no HELD reservation. Global population atomicity belongs to
   the separate root-owned ForestDevelopment repairs and their fault tests.
3. Funding, carving, failed attempted work and retirement preserve the
   actual kernel's subtree budget audit.
4. Unknown remains unknown through candidate, Regulator's bounded-trial
   selection, Proposal v2 and proposal_net. Selection does not manufacture
   a numeric benefit simply because an unknown trial is admitted.
5. ForestDevelopment refuses before crossing a tiny reserve, keeps
   flops_unfunded at zero, and promotes no structure or surviving weights.
   This checks the repaired contract rather than blessing historical debt.
6. Additional presentation/telemetry reads do not change the next cycle
   record or semantic continuation state on two isolated seeded engines.
   It reuses the existing observer parity canonicalization and checks
   real engine execution; the live database is never accessed.

The structure callbacks previously lacked fail_cost. That was verified by
source inspection during this task and repaired by the coordinating root
alongside this slice. S0 passes the integrated current source; it does not
retroactively certify the old source described in doc 127's historical C2.

Initial combined run: 10 tests passed, 0.594 seconds, including 100 generated
finite problems. Exact final compatibility-check counts are recorded by the
integrating lead in doc 128. No full suite, parity digest or crash drill was
claimed by this worker; those gates have one coordinating owner.

## Reproduce and remaining limits

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_doc122_conformance tests.test_inquiry -q
```

Tests use temporary SQLite stores and no network. No qualification seeds or
frozen results were changed. There is no live research integration, model
proposal generator, causal inference, robust admission solver or semantic
question generation in S1. The old ResearchService demand heuristic is not
silently redefined as EVSI; a future adapter must explicitly adopt this API
under a compatible horizon, purpose and cost convention.
