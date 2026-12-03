# 133 Finite trajectory admission (AEOD S2)

Status: implemented, opt-in engineering component. No Observatory dispatch
or external intervention is enabled. Implements the bounded S2 contract in
[127](127-doc122-implementation-plan.md), extending the arithmetic-only
counterexample in doc 120 to an executable finite-model checker.

## Behavior and boundary

`cognition/viability.py:path_survival` sums complete surviving path mass.
An unsafe prefix remains a failed path even if the state later recovers.
Horizon counts transitions; `include_now` controls whether the starting
state is included. Zero-horizon evaluation is supported, but action admission
requires at least one transition. No initial observation is assumed.

`admit` checks a bounded supplied set of continuation policies. Certification
requires **one policy** that begins with the proposed action and meets the
threshold in **every model**. Policies receive tuples of `(action, observation)`
pairs only. One history-to-action cache is shared across models for each
witness: indistinguishable histories cannot secretly receive model-specific
actions. Model and witness id/version are recorded in the result.

An optional supplied model posterior yields a diagnostic mixture. The worst
model decides admission; neither a high average nor separate successful
policies per model can certify. Without weights, mixture remains `None`.

Empty model sets return `inconsistent-model-set`. Exhaustion returns
`search-exhausted`; an unsuccessful witness search returns
`no-certified-continuation`, which is not proof of unsafety. Malformed inputs
and failing callbacks return `invalid-input` and `evaluation-failed`; none
admits. These two explicit failure statuses extend the proposed contract.

The search budget counts distribution entries (including zero entries), branch
visits and candidate examinations. It is not a compute ledger or a bound on
callback runtime. Callbacks are trusted, pure, terminating finite-model setup;
this API must not execute arbitrary external code. Actual dispatch must first
check authority and reserve execution resources through existing governance.
No separate scheduler, resource ledger or evolutionary controller is added.

Probability inputs are nonnegative finite numbers with row totals within
1e-12 of one; only that input drift is normalized. Rational arithmetic then
compares survival to the threshold exactly. Floating diagnostics can round a
survival value to 1.0 despite a tiny failure probability; certification still
refuses at epsilon zero. Guarantees are conditional on the normalized supplied
models, predicates and horizon, not actual-environment model adequacy.

For a fixed witness, each child branch has mass equal to its parent's mass
times transition and observation likelihoods. Summing surviving leaves thus
computes the joint path event by finite enumeration. Dropping a failed prefix
cannot remove any successful path. Testing the same witness against every
model then establishes the required `exists policy, for all models` condition
for that finite set; failing to find such a witness establishes no converse.

## Verification

Fourteen focused tests pass, including 100 generated three-state/two-action
models checked against independent full Cartesian path enumeration. These
also check longer horizons cannot increase survival for the same policy.
The seven doc 127 S2 acceptance requirements are covered: path history,
common-policy quantifier order, empty model sets, exhaustion, mixture versus
worst case, initial-state convention and observable-only policy inputs.
Additional cases cover first-action mismatch, identities, invalid inputs,
callback errors, exact budget boundaries and sub-floating-resolution failure.

Four in-memory mutations were each rejected by the corresponding deterministic
tests: forgetting an unsafe prefix, accepting any model instead of every model,
rounding before certification, and ignoring the search cap. No production
source was mutated on disk. Results: `results/main-consolidation/s2-mutations.json`.
The initial mutation harness could not run the generated test under a dynamic
module; the retained run uses 13 deterministic tests with zero harness errors.

```powershell
.venv\Scripts\python.exe -m unittest tests.test_viability tests.test_inquiry -q
```

This is not a live shield, infinite-horizon proof, policy synthesizer or
validation of autonomous developmental intelligence. S3 must supply evidence-
consistent models; S4 must supply authorized purposes and timing contracts
before later integration.

Final regression: **831 tests passed in 308.585 seconds**, zero failures.
The suite still emitted the previously observed socket ResourceWarnings.
The isolated 120-cycle default parity digest remains `d563c22e8301725a`.
Records: `results/main-consolidation/s2-{acceptance,parity,mutations}.json`.
The source and test hashes in the acceptance record identify this uncommitted
working tree; no production deployment or new commit is claimed.

## Research grounding

[Bastani, Model Predictive Shielding](https://arxiv.org/abs/1905.10691)
supports the backup-policy pattern under known dynamics. This implementation
uses the narrower finite witness formulation already specified in doc 127;
it does not inherit that paper's guarantees for an unmodeled cyber estate.
The common-policy, finite-horizon and model-containment conditions remain
explicit mathematical assumptions from doc 122.
