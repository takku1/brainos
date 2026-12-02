# 0009 Proposed consolidation around existing cognitive contracts

Date: 2026-12-02. Status: **proposed; not accepted for implementation**.

## Context

At `9921573`, live Forest development, paid research deliveries and
separate concept discovery use a common kernel but have different policy,
competence and continuation boundaries. Existing valuation candidates
already preserve unknown benefit, and Rev3 Activities already separate
intention, attempt, binding and job. Full continuation and global
lifecycle reconciliation remain open. The audit also reproduced two
specific contract defects (A03/A04).

## Proposed decision

Reconcile these existing contracts incrementally as described in
[109](../current/109-brainos3-unified-architecture.md). Retain the kernel,
Store, single Scheduler, Forest live ownership and Organization trial
workspace. Use typed artifact references and explicit resource/outcome
contracts; retain local policies and conditional mechanisms. Develop
only bounded opt-in slices after prerequisite contracts and tests.

This record supersedes no accepted ADR, does not rename package versions,
and authorizes no running-organism or data migration. A later accepted
decision that changes ADR 0004 or 0008 ownership must explicitly name the
supersession and its evidence.

## Alternatives

Continue independent integration (cheap initially, unresolved ownership
and recovery); one central optimizer/registry (uniform but unvalidated
and disruptive); ground-up replacement (maximum freedom, highest loss
of validated behavior); common contracts and incremental adapters
(recommended, with temporary integration cost).

## Consequences and revisit conditions

Proposed work and rollback conditions are in
[111](../current/111-brainos3-migration-plan.md). Research governs which
mechanisms become defaults, not diagram completeness. A01-A04 block
relying on the affected contracts; latent matched-cost/staleness and
lifetime cumulative-benefit gates remain open. Revisit if bounded
repair cannot meet a concrete requirement or a controlled experiment
contradicts the proposed economy. Acceptance criteria are in
[114](../current/114-brainos3-decision-criteria.md).
