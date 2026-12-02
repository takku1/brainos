# 0006: Enforce bounded progress in shared control mechanisms

Date: 2026-12-01. Status: accepted following the live stagnation audit.

Decision: src owns trial liveness/freshness/expiry, fair admission, and monotonic
cycle advancement. Demo code maps its population and evidence into those
contracts. Snapshot rendering reads cached control state; cycle execution
advances it. Retain the existing kernel governance and experiment defaults.

Alternatives: manually clear the current ghost trial; embed defensive rules only
in the cyber demo; or define reusable progress contracts (chosen). The last
option requires explicit evidence identities but prevents unbounded blocking.

Consequences: legacy trial samples with unknown provenance are not accepted as
independent evidence. Old trials restart a bounded evidence window, or cancel
immediately when a participant is gone. Opt-in routing exploration consumes
normal governed training budget. Revisit when asynchronous/distributed trials
require a different notion of clock or evidence identity, using a new ADR.
