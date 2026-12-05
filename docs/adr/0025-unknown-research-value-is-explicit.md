# ADR 0025: Unknown research value is explicit

Status: accepted, 2026-12-04.

## Context and decision

Proposal v2 preserves unknown benefit, but ResearchService.request requires a
float and Observatory passes zero despite reporting unknown benefit. Preserve
`None` as unknown through request/coalescing, snapshot and valuation. Admit it
only for exploratory requests in an explicitly ungated (`voi_gate=False`)
service. Existing capacity, resource reservation and caller admission limits
remain mandatory. Unknown research has no fabricated numeric priority: within
each direction known-value entries sort before unknown entries, whose order is
stable by age/key. No global optimizer or additional budget owner is introduced.

Reject unknown benefit in value-gated/reactive/strategic requests. Unknown
expected benefit cannot calibrate an expected/realized ratio, though measured
knowledge use can still be recorded. This enables bounded investigation, not a
guarantee that exploration will pay or permission to bypass authority.

Keeping zero conflates ignorance with evidence of no benefit. Inferring a
positive number would manufacture utility. A new exploration controller would
duplicate existing ownership. Numeric callers retain their existing semantics.

Verify unknown admission/refusal, mixed/coalesced values, persistence, ordering,
settlement and failure accounting alongside existing research tests. Revisit
when the integrated agenda can compare calibrated long-horizon estimates.
