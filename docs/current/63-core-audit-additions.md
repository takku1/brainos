# Core Audit Additions (doc 63; was 54)

Directive: audit src against the design record (docs 52-unified
roadmap, 53 Gate A, 62 developmental-regulation) and implement
what is documented but missing. Core stays a GENERALIZED
framework — no cybersecurity concepts enter src; application
semantics remain demo-side (Gate A boundary D).

## Already present (verified, not rebuilt)

Kernel (store/authority/resources/contracts), `development.
spending`, governed Forest training/growth/teach with causal
gate, `goal0_seq` cognitive loop, `Scheduler`/`Medium`/`Cell`/
`Lifecycle` composition via `Runtime` (exists; demo does not wire
it live — still honestly reported not-wired), pure measurement
(`complement`, `valuation` helpers), dynamic discovery, gating.

## Added this round (generalized core)

1. **Population membership** — `Forest.add_net` / `remove_net`
   (src/brainos/forest.py). The population is no longer fixed at
   construction; these are the only membership operations and
   they maintain nets/by_id, rho, last_trained, probe,
   slot_counts, regime_probe, discovery queue, and incident
   edges atomically, journaling `cell-added`/`cell-removed`.
   Refuses duplicates, unknown nets, and removing the last net.
   This closes the structural half of Gate A's High finding
   (demo hand-maintained six registries and produced ghost
   endpoints that crashed phase1 at cycle 494).
2. **Developmental candidate contract** — `valuation.candidate`
   (+ validate/unknown/net). Shared record for any alternative
   (execute, acquire information, relate, expand, create):
   purpose, deficiency, hypothesis, evidence, benefit WITH
   mandatory uncertainty (point scores refused), costs now and
   future, risk, evaluation, retention, estimator id. Unknown
   (benefit=None) is distinct from negative and never coerced.

## Demo refactored onto the core (Gate A governance closure)

- division/creation register children via `Forest.add_net`
  (lineage bookkeeping stays demo-side), checkpoint restore
  rehydrates ungoverned (`governed=False`, no charge).
- prune/suspend/merge remove via `Forest.remove_net`.
- Structural mutations are now governed in the demo Engine:
  lifecycle permit + budget hold/charge (`add-cell` 1000,
  `remove-cell` 250, demo-local costs) before the mutation;
  Refused means it does not happen. Reactivation restores via
  add_net. `_purge_ghosts` remains as a pre-cycle safety net.
- Minimal persistence fixture (doc 53e): core test retains a
  net, rebuilds, restores weights, verifies membership.

## Still missing / deliberately not done

- Runtime convergence (Gate C): Scheduler/Lifecycle stepped
  live instead of Forest-direct demo path. Not implemented.
- `V(m|s,g)` intent selector and deficiency-driven controller:
  specified in doc 62 §4; candidate contract is the
  first brick only. No controller implemented.
- VOI / recipient-benefit estimators, value-of-measurement:
  contract fields exist; estimators remain experiment-local.
- goal0_seq G1 A3/A4 checks + science: untouched, still gated.
- `_fund` budget-record discipline and goal0 base-tick permit
  boundary (Gate A mediums): documented, not yet closed.
