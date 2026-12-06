# ADR 0033: matched developmental alternatives in the measured profile

Status: accepted for measured-profile implementation, 2026-12-05. Extends ADRs 0030-0032.

## Design and acceptance

Use DevelopmentLoop's pressure diagnosis and ForestDevelopment's mirror,
reserve and governed promotion. A comparison hook inside the existing owner
runs persistent saturation/interference needs through one bounded tournament.
Alternatives are unchanged training, width, dense bottleneck, residual depth,
parallel internal branches, narrowing/flattening, peer consultation, delegation,
and functional division when responsibilities permit it. Unavailable options
are explicit; a single-responsibility cell cannot be divided by inventing work.

Every feasible arm begins from the same checkpoint and receives the same
acquisition-compute ceiling. Teacher inference, training and screening are
metered. Discrete training steps may leave slack; equal ceilings are not equal
wall time or identical actual expenditure. All arms share training and screening
samples. Only the screening winner and trained continuation see a separate
confirmation probe, with promotion gated on that fresh loss improvement.
Projected execution/holding cost and spawn/retire cost are explicit policy
inputs; the final cost gate includes the whole search expenditure, including
rejected attempts and confirmation. Each affected responsibility must remain
no worse than trained continuation. A candidate needs a margin-clearing loss
improvement, or lower projected total cost with nonworse confirmed competence;
the declared cost-adjusted improvement must be positive in either case.
No rewarded complexity, new controller, budget owner or registry is introduced.

Parallel residual branches share a stage input, have independent weights, and
sum into the existing skip path. A paired opposite-sign initialization preserves
the pre-transition function; subsequent task gradients distinguish the paths.
Residual and parallel stages can follow either the first hidden layer or a
dense second hidden layer; this supersedes ADR 0032's initial composition
restriction. Dense bottlenecks remain a separate acquisition candidate. Flatten removes a whole
parallel stage. Snapshots, digests and width operations include branch state.

Measured live composition enables topology and comparison; legacy controls
retain existing behavior. Checkpoints record comparison policy and outstanding
delegations, and restore them at the existing quiescent cut. Delegation expiry
restores valid previous owners through a scoped, journaled ownership transition,
even when there is no budget for new development or the regulator defers growth. Observatory
shows arm ceilings, actual costs, screening/confirmation losses and reasons.

## Alternatives and risks

First-success trials can prevent later options from being compared. Equal
training epochs favor cheap or expensive topologies inconsistently. A separate
executive duplicates authority. Use a bounded tournament at the existing seam.
Provider/paid external services are not invoked: consultation here means peers
external to the individual cell, using existing organization routing.

The cost conversion and maintenance horizon are declared policy assumptions,
not calibrated lifetime value. Independent confirmation reduces selection reuse;
it does not constitute scientific qualification. Reserve starvation may still
block development and must remain visible. Revisit policy/defaults based on
independent lifetime workload evidence.

## Verification

Require branch gradients and function preservation; ceiling admission and
conservation on blocked arms; continuation wins/ties, candidate confirmation
rejection, governed adoption, delegation expiry; topology/policy recovery; and
isolated measured-profile restart with unchanged legacy activation. Execute an
isolated comparison runner with matched envelopes and machine-readable results.

## Usage and observed checks

The Observatory measured profile now constructs ForestDevelopment with
`topology=True, comparative=True`. Direct callers can select these separately;
`comparative=False` preserves the historical trial path. The common default arm
ceiling is 40,000 native parameter-sample compute units. `cost_weight=.01`,
`execution_horizon=100` and `maintenance_weight=1.0` are explicit policy inputs,
not measured market or lifetime values. Existing trial allowances, confirmed
failure backoff and contextual memory bound proposed alternatives. Membership
changes keep their lifecycle permits; surviving-cell topology transitions require
an `adapt-cell` permit and journal before/after architecture inside promotion.

Run `py tools/topology_comparison.py --output results/topology-comparison.json`.
The report includes exact source hashes, seeds, ceilings, expenditure, projections,
confirmation outcomes and budget audits. The nine deterministic synthetic cases
triggered seven comparisons, with zero structural adoptions and all budgets
balanced. Two cases had no qualifying pressure. Positive screening improvements
were not automatically adopted: confirmation and the full search-cost gate kept
continued training. These are engineering fixture results, not held-out scientific
qualification or evidence that greater depth improves BrainOS.

`py -m unittest tests.test_topology_comparison tests.test_adaptive_depth -q`
covers real peer-ensemble adoption, distribution-shift rejection, per-task
preservation, branch/dense gradients, admission, division cost, delegation expiry,
policy recovery and isolated measured-profile adoption/restart.
`node --test tests/observatory_workbench_ui.cjs` covers the comparison table and
actual-layer/parallel/skip rendering in a canvas fixture.

The broad system-Python run executed 1,143 tests, with one skip and six errors:
one malformed-ancestor recall regression, reproduced and fixed by validating
actual snapshot shapes before import, and five semantic-module import errors
from the missing declared rfc8785 dependency. The corrected affected bundle and
the repository environment's 81 semantic tests pass; this is composite evidence,
not a claim that the original full command returned green. Shape validation also
rejects malformed dense/branch matrices atomically and accepts valid inherited
two-hidden-layer snapshots. Delegation expiry is checked separately under both
zero reserve and live regulator deferral.

Final verification: the affected 98-test Python bundle passes in `.venv`, all
81 semantic-contract tests pass there, all 10 Node UI fixtures pass, and the
changed files pass Ruff and `git diff --check`. The final nine-case evidence
report includes the finished source hashes. No historical live process was
restarted or its state rewritten.
