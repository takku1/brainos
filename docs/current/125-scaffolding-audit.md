# 125 Unused scaffolding audit

Date: 2026-12-02. Engineering audit on branch `agent/scaffold`, merged with
`refactor/engine` at `daf372c`. Nothing here is scientific evidence. The
question was which code in `src/` and `demo/` carries no load, and what to
do with each piece, under three owner rules: everything kept is
load-bearing, optional research mechanisms stay optional, and frozen
fixtures and evidence stay reproducible.

## Method

- **Module reachability.** An AST import graph over `src/`, `demo/`,
  `tests/` and `tools/`. It resolves relative imports, the 32 flat aliases
  in `brainos/__init__.py`, package `__init__` execution and the three
  subprocess launches in tests and `spiral_bench`. Roots were classed as
  live (`demo/observatory_server.py`, `brainos.app.runtime`), tests, and
  runners (every module with a `__main__` block, plus `tools/`). A module
  is dead when no root reaches it, or when only its own test does.
- **Symbols inside reachable modules.** `vulture` 2.16 at 60% confidence,
  run twice: over everything, and over `src`+`demo` without tests. The
  difference is the code reachable only from tests. `pyflakes` found unused
  imports and dead locals. Each hit was checked by hand for dynamic use
  (`Organization.apply` dispatches by name through `getattr`; HTTP handler
  methods; import-finder protocol methods).
- **Duplicates.** Structurally identical function bodies (AST hash) and a
  grep of every `math.isfinite` site.
- **Flags.** Every defaulted keyword in `src`/`demo` that no call site
  passes by name, and every Observatory CLI option.
- **Documentation dependence.** Every candidate name was grepped in
  `docs/` (current, ADRs and archive) and `README.md` before a disposition
  was chosen.
- **Gates for each commit.** Full `unittest` suite and the 120-cycle
  parity fingerprint `d563c22e8301725a` (doc 123), both green before every
  commit.

## Dispositions

(a) remove: dead, nothing depends on it. (b) keep-optional: research or
contract surface reachable by opt-in, dispatch or documented API.
(c) keep-frozen: evidence code, runners or data named by docs or
protocols. (d) consolidate: duplicate to merge.

### Removed or consolidated (applied)

| Finding | Disp. | Evidence |
| --- | --- | --- |
| `Runtime.recover` | a | No caller in src, demo, tests or tools. Callers and tests use `Store.reconcile_effects` directly. Its at-least-once redelivery caveat moved to that docstring, which previously said "once". Doc 124 mentions it only to say the Observatory never calls it. |
| `Lifecycle.dormancy_decision` | a | No caller, no doc. A pass-through to `valuation.lifecycle_costs`, which stays (named by doc 62 and the organization catalogue). |
| `valuation.scalar_cost`, `CATEGORIES` | a | No caller. Already listed as dead in the archived Rev3 spec (doc 81) and in STATUS v1. |
| `valuation` `import math` | a | Unused. |
| `EdgeAdapter.FLOP_PER_SAMPLE_EPOCH` | a | Never read. Metering is `2 * interface_params()`, which differs from 6 for joint edges, so the constant was also misleading. |
| `Forest._pick` local `rho_arms` | a | Assigned, never read. |
| `Forest._active_in` `getattr(self, "_edge_dirty", True)` | a | `_edge_dirty` is always set in `__init__`, and nothing subclasses or bypasses `Forest.__init__`. The default branch was dead. |
| `telemetry._entropy` | a | No caller. |
| Goal-0 probe dict first `"arms": list(arms)` | a | The same literal sets `"arms": agg` later, so the first value never survived. Output is unchanged. |
| `creation.py` `import math` | a | Unused. |
| Repeated finite-real-number check | d | One helper, `kernel.contracts.finite_number`, now serves `positive_time`, `continuation` clock restore, `Activities` deadlines, three checks in `proposals`, `control` evidence samples, the `Cell` clock and `Regulator.select_joint` cost. Semantics are kept, including the bool exclusion and `proposals`' stricter `type()` test. One deliberate change: an int too large for a float is now refused like any other non-finite value instead of raising `OverflowError` (only `Cell` handled it before). |
| `Exchange.OPEN` vs `_OPEN_SQL` | d | `OPEN` was unread and `_OPEN_SQL` repeated its states as literals. `_OPEN_SQL` is now built from `OPEN`, producing the identical SQL string. |

### Modules kept

| Module | Disp. | Who depends on it |
| --- | --- | --- |
| `brainos.experiments.*` (exp1a…exp1f, exp_goal0*, goal0) | c | Frozen runners (STATUS key decisions; doc 49, 55, 56). `exp_goal0_science` is reached by no import and has no `__main__`. Doc 56 runs it by name as the frozen analysis. |
| `demo/*_fixture.py`, `intent0`, `intent01`, `cyber1_env` | c | Frozen evidence fixtures, each named by its evidence doc and test. |
| `economics_probe`, `rev3_execution`, `communication_slice`, `communication_directory`, `cognitive_slice`, `epistemic_development`, `discovery_competence` | c | Runners cited with commands by docs 62, 95, 102, 103, 121, 126. |
| `demo/preserved/live-run-8077/` | c | Data cited by doc 51. |
| `brainos.app.continuation` | b | Opt-in common-cut profiles (doc 121, ADR 0011), reached from `cognitive_slice`, `discovery_competence` and tests. |
| `brainos.ecology.competence_adapter` | b | Opt-in adapter (doc 126). |
| `brainos.kernel.artifacts` | b | Reachable only from `test_compatibility_contracts`. It is the versioned artifact contract of doc 121 (M3), not yet wired by design. |
| `brainos.ecology.latent`, `.inheritance`, `cognition.directory` | b | Standalone optional mechanisms with fixtures (docs 105/106, 84/85, 103). |
| `src/spiral`, `demo/spiral_bench` | b/c | Track G, isolated optional research (docs 88, 89; doc 112). |
| `demo/governed_ops.py` | c | Reached only by `test_governed_ops`. It is the Gate C scoped-wiring equivalence evidence (docs 54, 57). The live path now calls `structure.spawn_cell` and `Budgets.fund` directly, so it fits doc 112's "redundant adapter glue". Removal needs a doc-owner decision, not an audit. |
| `demo/visualizer.py`, `demo/cyber_server.py` | b | Documented runners (docs 42, 61, 115). |
| `demo/probe_budget.py` | a, not applied | Unreachable. No `__main__` guard, so it runs on import and only from the repo root (relative `sys.path`). It is a one-off budget debug script. Doc 40 lists it as "Probe-budget utility", and this audit may not edit doc 40. Remove it together with that row. |

### Symbols kept inside reachable modules

| Symbol | Disp. | Why |
| --- | --- | --- |
| `Organization` ops `recombine`, `rollback`, `specialize`, `generalize`, `reweight`, `delegate`, `expire_delegations`, `strengthen`, `weaken`, `disconnect`, `spawn_blank`, `regenerate` | b | Dispatched by name in `Organization.apply` (`getattr(self, op)`) from the doc 80 catalogue. Static tools cannot see the call. |
| `Exchange.sweep`, `cancel`, `awaiting` | b | Named G1 transport contract (doc 101). |
| `Activities.retry_blocked` | b | The only transition out of `blocked` for a budget-refused, unattempted job. It has no caller and no test, so the transition is currently unexercised. A test should be added. |
| `Authority.revoke`, `cut_epoch`, `Scheduler.add_edge` | b | Kernel and scheduler API covered by tests. |
| `DevelopmentalMemory.penalty`, `credit_reuse`; `Regulator.select_joint`; `ReliabilityLedger.calibration_error`; `valuation.voi_net`, `proposal_net`; `artifacts.*_reference` | b | Research mechanisms and M1/M3 contracts (docs 91, 116, 79, 62, 121) with focused tests. |
| `valuation.lifecycle_costs`, `regret` | b | No caller. Doc 62 and the organization catalogue name them as the valuation helpers, so they are doc-held. Candidates to remove with a doc-62 note. |
| `controls.solo_view` | c | Part of the 1B-C environment used by the frozen `exp1bc`. |
| `tasks.RealConnector` | b | The documented refuse-until-configured safety boundary (doc 61). |
| `cognition.epistemic.ResearchService.maintenance_cost` | a, not applied | No caller and no doc. `epistemic.py` was outside this audit's write scope. |
| `creation.py` `child.curriculum` | kept | Never read by any decision, but `continuation.register_forest` captures `vars(net)`. Removing it would change the opt-in cut contents for legacy-arm children. It is recorded in the journal anyway. |
| Frozen-code lint (`goal0.py` `spend_note`, `goal0_seq` `blocked`, unused imports in `exp1b`, `exp1bc`, `exp1br`, `exp1f`, `coordinated_fixture` `grads`/`ri`, `economics_probe` `REGIMES`, `spiral_bench` locals, `discovery_competence` `PRIMARY_RAW`) | c | Frozen bytes. Reported, not touched. |

### Duplicates not consolidated

| Duplicate | Why left |
| --- | --- |
| `_rng` in `goal0_seq`, `experiments/goal0`, `intent0_env`, `tasks` | Three copies are frozen. `tasks` is live and must not import frozen code. |
| `_seed` in `creation`, `division`, `cyber_env._eff_seed` | The legacy comparison arm plus a module that frozen runners import. A shared helper would couple them for three lines. Revisit when the legacy arm is retired. |
| `exp1b`/`exp1br` `pooled_measure`, `_cal_hash`, fixture helpers | Frozen. |
| `telemetry._f` vs `observatory._shared._finite_or_none`; `telemetry` nested `clean` vs `discovery.gates._finite` | Both partners are outside this audit's write scope (Observatory, discovery). Merge them in the services restructure. |
| `cognition.directory.record` error check | Accepts bool where the shared helper refuses it. It sits on the G5 evidence path, so it was left alone. |

### Flags

No boolean flag in `src` or `demo` is unset everywhere. Twelve defaulted
tunables are never overridden (for example `admit_fairly(max_idle=)`,
`ForestDevelopment(train_n=)`, `governed(preconditions=)`,
`ResearchService(intensity_floor=)`). All are read at their defaults, so
none is dead. Every Observatory CLI option reaches `Engine`.

### Stale comments and claims

| Location | Claim | Code |
| --- | --- | --- |
| `Store.reconcile_effects` docstring | "Apply each PENDING effect once" | At-least-once across crashes. **Fixed** with the `Runtime.recover` removal. |
| `brainos/__init__.py` docstring | "instead of 31 shim files"; package lists | 32 aliases. Lists omit `kernel.artifacts`, `kernel.recovery`, most `cognition`/`ecology` modules. Reported. |
| `telemetry.COVERAGE` | `ecology.structure`, `cognition.development (DevelopmentLoop)`, `ecology.organization` are "not-wired; demo uses devops.py" | The measured default (`--development measured`) runs `ForestDevelopment`, which imports `DevelopmentLoop` and `Organization` and calls `structure.spawn_cell`/`retire_cell`. `monitor.coverage()` does not override these rows, so the operator sees "not-wired". Reported. |
| doc 124 line 191 | "never calls `Runtime.recover`" | The method is gone. The equivalent statement is "never calls `Store.reconcile_effects`". Docs owner. |

## Findings in Observatory files (for the services agent)

Re-checked against the restructured services after the merge. `churn`,
`probe_stats` and the 24 unused `observatory_server` imports are already
gone.

1. `monitor.coverage()` (and `telemetry.COVERAGE` under it) reports
   `ecology.structure`, `cognition.development` and `ecology.organization`
   as not-wired while measured development uses all three. Override them
   by `e.development`.
2. `science_registry.py` lines 98 and 118 say epistemic and reliability
   are "not yet wired into live observatory". The framework wires both
   (coverage reports `live` and `partial`).
3. `observatory_server.py:281` uses `getattr(self, "divide_flag", False)`.
   `divide_flag` is always set in `__init__` (and on restore), so the
   default is dead.
4. 26 `getattr(self, X, None)` reads remain in `development`, `devops`,
   `discovery` and `persistence`. Where `Engine.__init__` always sets X,
   the default branch is dead. Declaring those attributes once on the
   Engine would let the mixins read them directly.
5. `_shared.py` is a star-import hub: 33 names exist only to be
   re-exported. `devops`, `intent`, `persistence` and `readouts` also
   import `_clean`, `_finite_or_none`, `_guard_seed`, `_int`, `_num` by
   name without using them (13 unused names).
6. `_shared._finite_or_none` duplicates `telemetry._f`. Keep one.

## Counts

Filled in at commit time below.
