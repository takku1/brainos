# 0015 Authorized purpose and evidence contracts

Status: accepted for opt-in doc 127 S4; Semantic Contracts production port remains gated.

## Context and decision

S0–S3 supply bounded inquiry/trajectory/model calculations. They cannot define
their own external utility or constraints. The Semantic Contracts standalone
tests also show that current trusted versions, scoped references and real
receipts must govern acceptance. Implement S4 local contracts using existing
Store, Continuation and governed-job owners; do not transplant the test registry.

`kernel/purposes.py:Purposes` is the operator-side owner of immutable versioned
purpose records and current pointers. Records contain unit, positive horizon,
named viability predicate and named hard constraints, not executable code.
Only configured operator identities can authorize/revise through this trusted
local API. Learners receive a read-only view. As with existing Budgets, trusted
kernel/handler Python is not an adversarial-code sandbox; untrusted messages
cannot choose the issuer or access the writer.

Proposal v2 purpose resolution is explicit and opt-in. Require a pinned integer
purpose_version, resolve the current record, match units and respect the declared
horizon. A trusted precondition callback in governed_job runs inside both
admission and commit transactions. A stale purpose refuses promotion; attempted
cost remains charged by the existing job machinery. Default callers unchanged.

Purposes is already durable in Store. Its continuation adapter snapshots and
verifies exact durable state; it never rewrites an advanced authority ledger to
an older owner snapshot. Captured-DB restore remains owned by Continuation.

Add optional event_time/collected_at/config/event_id metadata to observation and
knowledge APIs. New explicit times use UTC epoch milliseconds. Legacy runtime
observed_at remains in its original clock domain and is never relabeled as UTC.
Missing metadata stays None. Join keys require known event identity, source,
event time and configuration; they do not confer independent support or truth.

## Alternatives and checks

Automatic migration of all old proposals would change live defaults and invent
purpose authority. A second purpose/semantic controller would duplicate owners.
Inferring event time from collection time would fabricate causal ordering.
Rewriting Store purpose history on owner restore would revive stale authority.
All are rejected.

Test non-operator refusal, immutable revisions, stale/unknown resolution,
read-only learner surface, unit/horizon constraints, commit-time revision with
attempt cost retained, legacy unknowns, delayed collection joins, configuration
separation, atomic metadata errors, copied-DB continuation and unchanged parity.
Integration owner: lead. No new runtime dependency, live migration or deployment.
