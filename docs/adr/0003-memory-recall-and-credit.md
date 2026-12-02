# 0003: Select usable memory and conserve credited savings

Date: 2026-12-01. Status: accepted for implementation.

Context: memory recall without a caller profile breaks competence ties by
insertion order. The live creation path checks shape only after selection,
so an incompatible winner hides usable candidates. Avoidance credit adds the
same saving to every matching trace, overstating retention value.

Decision: allow an optional caller compatibility predicate before recall
ranking. Preserve key similarity and explicit profile-closeness scoring;
break equal scores using coverage and lower finite nonnegative archived error
on requested keys, then freshness and stable identifiers. No-profile recall
uses that same competence tie-break. The live caller supplies its existing
dimension test before selection. Old snapshots require no migration.

Allocate each caller-reported avoidance saving equally across matching failure
traces, conserving its total. Reject negative/nonfinite savings before mutation;
missing traces earn no credit. Reuse credits require a retained unit trace.
These amounts remain caller estimates, not measured causal savings. Keep live
reuse credit off until a matched reacquisition comparison can support it.

Alternatives: leave behavior unchanged (retains audited defects); rank solely
by error (ignores requested responsibilities and profile-closeness contract);
credit every trace (duplicates one saving); credit only one trace (arbitrary
causal attribution among matching failures). Equal allocation makes no claim
that any particular trace caused all of the avoided work.

Verification: regressions for competence, explicit profiles, invalid metrics,
incompatible winners, credit conservation and invalid/missing credit. Exercise
the live creation path using an isolated fixture. Optional API changes retain
existing callers. No new dependencies or live-state migration. Revert this
slice if recall violates compatibility or credited totals cease to balance.

Risks: archived errors may be stale or measured on different probes; this
ranking is not proof of future transfer. Compatibility predicates are trusted
caller code. Equal allocation is an estimate, and retention remains driven
partly by its configured prior. Revisit after a preregistered Memory-1 study.
