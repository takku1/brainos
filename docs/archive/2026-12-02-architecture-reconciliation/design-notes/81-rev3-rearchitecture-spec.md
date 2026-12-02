> Historical design note archived 2026-12-02. Read the [current architecture](../../../current/01-architecture.md) first. Original content retained; local links rebased.

# Rev3 Rearchitecture Spec (from Rev2 guide)

**Naming clarification:** this is the historical Rev2-derived build plan.
The subsequently supplied root `BrainOS_Cumulative_Cognitive_Architecture_Rev3.html`
defines the newer intention/activity/binding/job destination. See
[95 execution consolidation](../../../current/95-rev3-execution-consolidation.md) for the
reconciliation and current engineering evidence. Completed work and frozen
scientific protocols cited below remain intact.

Rev2 (`BrainOS_Cumulative_Cognitive_Architecture_Rev2.html`) is a design
synthesis, not implemented capability. This doc is the buildable subset:
what we keep, kill, and add first — all stdlib-only, all testable, none
touching frozen evidence (`cognition/goal0_seq.py` bytes, `experiments/*`,
1B-C metric/gates, spent/sealed seeds).

## Target layers (owner in parens)

- L0 trusted kernel — `kernel/{store,authority,resources,governance,proposals}`
- L1 unified runtime/ecology — `app/runtime` + `ecology/{scheduler,medium,lifecycle,forest,organization,interoception}`
- L2 cognition/selection — `cognition/{epistemic,regulation,development,reliability}` + `ecology/{valuation,complement}`
- L3 capability/memory contracts — NEW `capabilities/skills` + `KnowledgeBase`
- L4 observatory read-only — `demo/observatory/*` (projections only)
- L5 experiments — `experiments/*` + NEW `experiments/rev3_stream.py`

## Keep (do not rewrite)

`kernel/governance.governed()`, `store` hash-chain + PENDING reconcile,
`authority` epoch/ttl/revoke, `organization.trial` keep-only-if-pays,
`development` cheapest-first trial, `complement` cosine + lookahead,
`reliability` lineage/Brier/`effective_n`, `lifecycle` archive/wake/retire.
`goal0_seq.py` bytes FROZEN (hash-gated); `experiments/*` frozen runners.

## Kill / retire (contract violations, done compatibly)

- Forest auto-mint 1e12 measurement budget: deprecated; new
  `require_explicit_measure=True` strict mode requires explicit budget.
  Default path kept working with a journaled warning (frozen tests rely on it).
- `run_arm` living in production `forest.py`: documented as harness location;
  relocation deferred (frozen imports).
- Dead/deprecate: `contracts.positive_time`, `valuation.scalar_cost`
  (single-use); CATALOGUE `implemented=False` entries must return
  `Refused(why_not)` when dispatched, never AttributeError.
- Errors unify on `Refused` (a `ValueError`, so old handlers keep working).

## Add (new modules, stdlib-only)

- `kernel/proposals.py` — Proposal lifecycle (proposed → prioritized →
  authorized → executed → verified → retained; abandoned/blocked completed
  with expected-vs-measured). Joint knapsack/set-packing reference selector
  consumed by `regulation.Regulator.select` (Rev2 §07).
- `capabilities/skills.py` — versioned executable SkillSpec
  (I, pi, beta, cost, authority, validation, rollback) + registry (Rev2 §09).
  Language descriptions stay hypotheses until tested.
- `ecology/interoception.py` — viable-band error, tau-filtered pressure,
  lambda shadow-price, reserves, anti-windup + min-service floor (Rev2 §06).
  Scheduler pressure writes today; nothing reads gain()/pressure() yet.

## Implement first (F1–F5)

- F1 multi-unit governed holds + proposal metadata fields
  (deadline/preconditions/rollback/idempotency-key/receipt).
- F2 finite-pool enforcement (strict mode + tests).
- F3 lineage-aware aggregation (pool via `effective_n`/log-odds;
  KB corroboration counts dependency groups, not raw sources).
- F4 perf without semantics change (KB valid-count cache, decorate-sort,
  Organization reverse index, Forest edge index + emergence memoize,
  float order preserved).
- F5 tooling gates (`[tool.ruff]`/`[tool.pytest]`) before P1/P2 refactors.

## Phased plan

- Phase 0 tooling + profile (388 green).
- Phase 1 governance core (F1+F2; Gate-1 acceptance).
- Phase 2 epistemics (F3 + proposal lifecycle + joint selector).
- Phase 3 structure + memory (trial reuse, executable skills, offline sleep
  consolidation with audit, write-failure surfacing).
- Phase 4 streams + stability (`rev3_stream.py` A–F arms, Pareto endpoint,
  paired seeds/bootstrap/multiplicity/power/sealed eval/negative controls).

Fresh science needs fresh seeds + new prereg/manifest — never spent pools
(31–110, 200–279, 720–727, 600–613, 700–702, 740–747, 800–807) or sealed
(9021/9022, 903/904).

## Non-goals

No phase/Kuramoto program until §12 arms show it beats tags/attention/TDM;
no hard-RT/Jacobian embodiment or Continual World/LIBERO arm in core; no
active-inference-exclusive outer loop; no pixel world models, naive chains,
or headline memory-product buys; no global sleep, population/diversity
rewards, weight-similarity merges; no touching frozen bytes; no novelty
claims (KoPE/astrocytic-transformer/MURI/Habitat) without §12 falsification.
