# 0012: Opt-in compatibility envelopes on existing owners

Status: accepted, 2026-12-02 (M3 contract slice).

## Decision

Extend the existing Proposal with an explicitly requested schema 2. Preserve
legacy Proposal and scalar candidate behavior. Require a principal, context and
competence versions, distinct evidence roots, matched continue reference,
valuation horizon/unit/resource conversion, bounded trial, qualification rule
and recovery owner. Unknown and incomparable estimates remain unranked. The
valuation helper checks applicability and comparison compatibility; it does not
issue authority or reserve resources.

Typed artifact references retain namespace, owner, version/digest, producing
receipt, applicability, qualification and dependencies. Trusted composition
supplies typed owner resolvers. Resolve against the canonical owner's current
reference and the payload digest, then check an actual completed governed-job
receipt that binds that digest. Dependency traversal is bounded. Another
principal's material requires an explicit allowlist. The payload stays with its
existing owner and ledger.

## Alternatives and limits

Forcing new fields onto legacy candidates would fabricate missing provenance
or break frozen controls. Treating all costs as interchangeable scalar values
would silently rank incompatible estimates. A separate artifact store would
duplicate existing owners. Explicit envelopes add validation and adapters while
preserving old execution paths.

These are compatibility mechanics. Producer completion is not independent
scientific qualification; the typed owner must establish that separately.
Envelopes do not prove that a purpose reference is authorized: execution still
uses existing authority and budget checks. No default selector is switched.
Revisit with measured overhead, additional resource domains, cross-principal
policy requirements, or qualification adapters beyond the pilot profile.
