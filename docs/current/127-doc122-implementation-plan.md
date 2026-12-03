# 127 Implementation plan for doc 122 (developmental control and inquiry)

Current status (2026-12-03): the baseline foundation/recovery/competence
implementations are merged into `main` (`ed62f6d`). This document remains a
design plan for the later slices. S0 conformance and S1 finite pure-observation
valuation are implemented and engineering-tested in [132](132-finite-inquiry.md),
with integrated checks in [128](128-main-consolidation.md). They are not live
research dispatch. S2 finite trajectory admission is now implemented and
engineering-tested in [133](133-finite-trajectory-admission.md), also without
live dispatch. S3 bounded-error model sets now pass focused engineering checks
in [134](134-bounded-error-model-sets.md). S4 local purpose/evidence contracts
are now implemented opt-in in [136](136-authorized-purpose-and-evidence.md),
with focused tests and unchanged parity. S5 now has an opt-in capability and
matched-cost fixture evidence in [138](138-adaptive-instrumentation.md), including
a negative null result; S6 onward remains gated. The
owner's standalone-first Semantic Contracts review tracked in [135](135-semantic-contract-conformance.md).
Q1 is now resolved by the owner: local language-model-assisted and structural-only
S6 arms, no external API spending, with model access removed during independent
qualification. [140](140-governed-semantic-proposals.md) records the verified local
pin and optional provider foundation. This does not complete S6 or S9.
Source citations below retain
their original baseline.

Status at authorship: **proposed plan, 2026-12-02. Design only.** No source, test, demo or
frozen file is changed by this document. It maps every mechanism in
[122](122-developmental-control-and-inquiry.md) to the code at `99950fb`
(then head of `refactor/engine`, now an ancestor of main; the doc [123](123-engine-foundation-refactor.md)
foundation work), orders the work into verifiable vertical slices and names
what each slice must prove. Doc 122 remains a research reference; this plan
does not promote it into the implemented architecture ([01](01-architecture.md))
or change the ownership contracts in [109](109-brainos3-unified-architecture.md)
and [110](110-brainos3-ownership-and-dependencies.md).

Read for this plan: 122, STATUS, 00, 01, 107-114, 118-121 (both 121 files),
123, ADRs 0009/0011/0012, and the source of `kernel/*`, `app/*`,
`cognition/{regulation,development,acquisition,concepts,epistemic,activities}.py`,
`ecology/{forest_development,valuation,organization,complement,exchange,structure}.py`,
`capabilities/*`, `demo/observatory/{discovery,framework}.py`,
`demo/discovery/*`, `demo/cognitive_slice.py`, `demo/epistemic_transfer.py`
and `tests/test_discoverymath.py`. Code claims below cite `file:function`
and were read at `99950fb`; nothing was executed for this plan except a
read-only AST scan of `governed()` call sites (section 8, C2).

## 1. Summary at the inspected baseline

Doc 122 asks for four coupled things: identify the world, act under
authorized constraints, develop instruments and procedures, and develop
organization. The repository already has most of the *contract* vocabulary
(unknown value, proposal v2, typed artifact references, matched trained
continuation, provenance and correlated-evidence handling, a conserved
ledger). At that baseline it lacked almost all of the *epistemic and constraint
mathematics*: there is no belief over models, no consistency set, no
probe valuation outside a test file, no trajectory-viability check, no
authorized purpose/viability record, no observation-configuration choice
and no procedure grammar. The current S0–S2 implementation delta is recorded
above and in docs 132–133; the tables below retain their baseline assessment.

The plan therefore builds small, pure-Python, finite-exact calculators and
typed records in `src` first (they need nothing from the in-flight work),
then the authority and evidence records that touch the Store, then one
integrated demo experiment that is allowed to fail. Organizational and
procedural development come last because they depend on the Forest
competence adapter owned by doc 126.

Slice order: **S0 conformance tests → S1 finite probe value → S2 finite
trajectory viability and robust admission → S3 bounded-error model sets →
S4 authorized purposes and evidence time/configuration → S5 adaptive
instrumentation → S6 integrated unfamiliar-capability experiment → S7
net-value developmental acceptance → S8 bounded procedures (CEGIS) → S9
governed semantic proposer (owner decision).**

## 2. Constraints that shape every slice

1. **Zero runtime dependencies in `src`.** `pyproject.toml` declares
   `dependencies = []`; the numeric kernels are pure Python and doc 123
   rejects NumPy because it would change float results and invalidate frozen
   evidence. Therefore every calculator below is pure Python over finite,
   enumerated objects. Third-party libraries (section 7) may be used only as
   pinned optional extras in tests or evaluator cross-checks, never imported
   by `src`.
2. **Parity.** Every slice that touches a live Observatory path must reproduce
   the doc 123 parity digest `d563c22e8301725a` with the new path disabled,
   and must be opt-in (ADR 0012 pattern: legacy callers unchanged).
3. **Frozen evidence.** Frozen runners, preregistrations and sealed seeds stay
   byte-identical. New experiments get a new preregistration and a fresh,
   audited seed namespace (107 A10).
4. **Owners.** No second controller, ledger, knowledge store or population
   (122 §5, 109). New code is either a pure calculator, a typed record owned
   by an existing owner, or a trusted-setup registry with operator-only writes.
5. **Kernel isolation.** `kernel/` imports nothing from ecology, cognition or
   demo (110). Only authority-like records (purposes) go in `kernel`.
6. **Domain-free `src`.** Cyber vocabulary, hidden truth, predicates over cyber
   state and primitive implementations stay in `demo/`.
7. **Continuation.** Every new persistent policy state must be a registered
   continuation owner with `snapshot_state`/`restore_state` and a schema
   version, using whatever doc 124 lands for arbitrary interruption.

## 3. Mechanism map

Legend for **Status**: *exists* (implemented with the semantics 122 asks),
*partial* (implemented with a different or narrower semantics), *missing*.
**Where**: `src` (general framework) or `demo` (cyber application).

### 3.1 State, ownership and events (122 §2)

| 122 object | What exists | Status | Missing | Where |
| --- | --- | --- | --- | --- |
| \(\mathcal H_t\) epistemic artifacts/relations | `cognition/epistemic.py:KnowledgeBase` (claims, epochs, dep groups), `cognition/concepts.py:ConceptRefiner` (provenance, lineage), `kernel/artifacts.py:artifact_reference/resolve_reference`, `ecology/exchange.py:Exchange._observe` | partial | Typed hypothesis/model records (candidate \(G^M\), parameters, assumptions, identification status); "ignorance" as a typed view | `src/cognition` |
| \(\Theta_t\) executable competence | Forest TinyNets, `cognition/activities.py` competence records, `capabilities/skills.py:SkillRegistry`, `AcquisitionLearner` tables | partial | Forest competence adapter with versions (109; owned by doc 126) | `src` (126) |
| \(\Xi_t\) organization/activity | `ecology/organization.py:Organization`, `ResponsibilityRouter`, `ecology/scheduler.py:Scheduler`, `Activities`, `cognition/development.py:DevelopmentLoop` | exists | Per-cell concurrency capacity (see 3.4) | `src` |
| \(L_t\) trusted ledger | `kernel/store.py:Store`, `kernel/resources.py:Budgets`, `kernel/authority.py:Authority` | exists | Nothing structural; see conflicts C2/C3 | `src/kernel` |
| \(\Gamma_{\rm ext}=(U,\mathcal V,\mathcal C)\) authorized purposes, viability, hard constraints | Purpose strings and intent configuration (109 ontology); permits; budgets | **missing** | Operator-authorized purpose record: utility unit, horizon, named viability predicate, named hard constraints; learning cannot write it | `src/kernel` record + `demo` predicates |
| Evidence: producer, roots, event/collection time, versions, applicability, dependencies | Exchange roots from records only (`Exchange._roots`), `observed_at` (`_observe`), `evidence_age`, `independent_support`; KB `dep_group`, `epoch`, `cycle`; artifact `receipt`, `epoch`, `dependencies` | partial | **Event time** distinct from collection time; **observation configuration** id/version on every observation | `src` |
| Action triple \(a=(u,\iota,d)\) | \(u\): `capabilities/primitives.py:PrimitiveExecutor.perform`; \(d\): `DevelopmentLoop.step`, `ForestDevelopment.step`, Activities jobs | partial | \(\iota\): no observation-configuration action exists anywhere | `src/capabilities` |
| Versioned causal dependencies for async work | `governed_job` identity digest, Activities `depends`, artifact dependencies | exists | — | `src` |
| Snapshot polls do not dispatch | Doc 123 `_cycle_core` / `_present` split, `advance()` | exists | — | `demo` |

### 3.2 Identification (122 §3, first half)

| 122 mechanism | What exists | Status | Missing | Classification |
| --- | --- | --- | --- | --- |
| Fixed-model state filter \(b^M_{t+1}\) | Nothing generic. `AcquisitionLearner` keeps empirical return means per context (`_learn`), not a belief | missing | Finite discrete Bayes filter over enumerated states with explicit likelihood keyed by observation configuration | Engineering (finite); research beyond |
| Parameter/structure uncertainty, representation change by mapping or re-inference | `AcquisitionLearner.forget_source` drops estimates on representation change; ConceptRefiner lineage | partial | Explicit mapping or re-inference record when a representation changes; joint factors that keep correlated evidence | Engineering for the record; research for inference |
| SCM, interventions vs conditioning vs counterfactuals | Nothing | missing | Typed hypothesis record: edges, declared intervention targets, confounding assumptions, identification status ∈ {identified-observational, identified-interventional, unidentified, untested} | Record: engineering. Discovery: research-gated |
| Proposal \(Q_\eta\) from encounters, affordances, gaps, contradictions | `regulation.py:diagnose/propose`, `DevelopmentLoop.measure`, `ResearchService.request` (caller-supplied questions), `ConceptRefiner._candidates`, `demo/discovery/development.py:DevelopmentalAgent` (chooses among supplied options) | partial | Encounter-triggered proposals without anomaly; questions not supplied by a template | Research-gated |
| \(J_{\rm MDL}=L(M)+L(D\mid M)\), held-out comparison, search cost counted | `ConceptRefiner.refine`: held-out MSE plus `complexity_cost` per extra concept | partial (different criterion, C1) | Codelength scorer in bits for finite discrete families; search/selection cost charged | Engineering for the scorer; benefit research-gated |
| Consistency set \(\mathfrak M_t\), empty-set semantics, versioned regimes | Nothing | missing | Finite enumerated model set with interval process/measurement bounds and initial-state ambiguity; `empty` status that triggers investigation, never safety | Engineering (finite) |

### 3.3 Decision and constraint (122 §3, second half)

| 122 mechanism | What exists | Status | Missing | Classification |
| --- | --- | --- | --- | --- |
| \(J^{\rm gross}\), \(J^{\rm net}\), costs counted once, declared conversion | Proposal v2 `valuation.unit/rates`, `valuation.proposal_net` (same conversion required), `candidate_net` | exists (contract) | Nothing produces horizon-H net values from a model | Engineering |
| \(V_{\rm probe}(q)\) / EVSI for pure observation | `tests/test_discoverymath.py:inquiry_value` (finite exact, test-only). `epistemic.py:ResearchService.value` is a calibrated requester-gain heuristic (C4), disabled live (`demo/observatory/framework.py:FrameworkServices.__init__`, `voi_gate=False`) | partial | Generic finite EVSI in `src` with a common bounded decision set, cost excluded and reported separately, explicit refusal when the pure-observation preconditions fail | Engineering |
| Information gain as diagnostic only; unknown value bounded allowance | `valuation.candidate(benefit=None)`, Proposal v2 `status=unknown` + reason, `Regulator.select` `trial_budget_frac` | exists | — | — |
| Dual control / full-trajectory inquiry comparison | Nothing | missing | Comparison of whole continuations when inquiry changes state or time | Research-gated |
| \(\mathcal A_{\rm safe}(b_t)\), path-history survival, chance constraint | Path-enumeration check in `tests/test_discoverymath.py:test_trajectory_viability_is_not_product_of_marginals` only | missing | Exact finite-horizon path survival over a finite branching model, history indicator kept | Engineering (finite) |
| Robust order \(\exists\pi\,\forall M\) with one history-based policy; mixture vs worst case | Nothing | missing | Admission that is sound but incomplete: witness continuation drawn from a trusted finite set, checked against every model in \(\mathfrak M_t\) | Engineering (finite witness); research for synthesis |
| Authority deterministic at dispatch | `Authority.check` (scope, epoch, expiry, foreign clock) | exists | — | — |
| Counterexample-guided policies | `SkillSpec` contract (initiation, policy, termination, validation, rollback) | partial | Bounded grammar over registered operation names, counterexample store, recheck of old and held-out cases | Engineering for grammar/checker; benefit research-gated |

### 3.4 Internal development (122 §4)

| 122 row | What exists | Status | Missing | Where / dependency |
| --- | --- | --- | --- | --- |
| Typed concepts/rewrites | `ConceptRefiner._apply` split/merge with provenance, parents, version | partial | Assimilation vs accommodation as typed rewrite kinds; protected-competence check before accepting a rewrite | `src/cognition`; 126 for competence |
| Abstraction (causal abstraction maps interventions) | ConceptRefiner groups observation keys by outcome profile | partial | Intervention mapping between levels (Rubenstein et al.) | Research-gated; not scheduled |
| Adaptive instrumentation | Nothing | missing | Governed, versioned observation configuration choice | `src/capabilities` + `demo` instruments (S5) |
| Procedures/compilation | `SkillSpec`, `SkillExecutor.execute` (governed, `fail_cost=cap`), `governed_job` receipts | partial | Composition, applicability/termination/recovery contract per composed procedure, savings vs deliberation accounting | `src/capabilities` (S8) |
| Concurrent activities \(\sum_j B_{ij}c_{ij}\le C_i\) | Activities bindings with isolated working state; `Scheduler.step_jobs(slots)` global slot count | partial | Per-cell capacity \(C_i\) across bindings; versioned joins exist via `depends` | `src/brainos/cognition/activities.py` |
| Transfer/interference \(T_{ij}\) | `ecology/complement.py:lookahead_affinity` (ratio \(Z_{ij}/Z_{ii}\), one full-batch step), used by `DevelopmentLoop.measure` | partial (C5) | Directional held-out estimate averaged over batches, absolute units | `src/ecology` (S7) |
| Fission/delegation/merging \(V(d)\) with matched continuation | `Organization.trial(train=...)` trains the unchanged organization as the counterfactual continuation (doc 67) | partial (C6) | Transition and maintenance costs inside acceptance; conversion of loss delta to utility units | `src` (S7); D4/D5 gates |
| Mentorship | `Organization.teach/inherit`, `ecology/inheritance.py:critical_adopt` | partial | Independent qualification with parent access restricted | M6; not in this plan's first wave |
| Communication | `Exchange` (receipt ≠ learning), `Directory`, fixtures 102/103 | partial | Live recipient assimilation; matched with/without-delivery outcome on live path | M5 |
| Retention/negative memory | `cognition/devmemory.py:DevelopmentalMemory` (`should_skip`, `credit_avoid`, `recall`, `evict`), KB epochs | partial | Dependency-aware invalidation via artifact references (M3 owner adapters) | M3 / doc 126 |

### 3.5 Evidence, incentives, accounting (122 §5)

| 122 claim | What exists | Status |
| --- | --- | --- |
| External text is data, never execution authority | `PrimitiveExecutor` allowlist, `SkillExecutor` trusted bindings, `demo/epistemic_transfer.py` never executes document text | exists |
| Disagreement is not corroboration; copies are not witnesses | `ReliabilityLedger`, `error_correlation`, `effective_n`, `lineage_pool`, KB `dep_groups`, `Exchange.independent_support` | exists |
| Proper scoring on resolved outcomes | `ReliabilityLedger.brier/skill/calibration_error` | exists |
| Join by event time/configuration | Not possible: no event time or configuration field (C9) | missing |
| `available + held + spent = issued − exported` | `Budgets.audit` checks `available + spent + held = capacity` over a subtree; `fund` raises capacity | partial (C3) |
| Failed attempts remain paid after rollback | `governed_job` charges cap on failure; `governed` charges only when `fail_cost` is given | partial (C2) |
| Governed semantic models with borrowed knowledge recorded | Nothing | missing; owner decision (Q1) |

### 3.6 Evaluation (122 §6)

| Hypothesis | Existing evidence | What the plan adds |
| --- | --- | --- |
| Inquiry helps | 120: exact finite EVSI only; 121 transfer: questions supplied by template | S6 primary endpoint |
| Abstraction helps | 120/121: concept arm ties equal-cost raw arm; 121 transfer ties caching by construction | S6 secondary; needs doc 126 hidden-encoding world (R28) |
| Challenge helps | 79, 103 (verification probe) | S6 matched-cost challenge arm |
| Capability learning helps | None beyond 121 transfer caching tie | S8 |
| Retention helps | 121 transfer 85 vs 43 units, caching also 43 | S6 no-retention arm |
| Organization helps | 67, 86, 89 (fixtures), 51 (solo won in cyber) | S7, then doc 113 |

## 4. Contracts for the new pieces

All new modules are opt-in and pure Python. Signatures are the proposed
public contract; field names may change in review, semantics may not.

### 4.1 `src/brainos/cognition/inquiry.py` (S1)

```python
def finite_probe_value(prior: dict[str, float],
                       likelihood: dict[str, dict[str, float]],   # h -> y -> p(y|h, config)
                       utility: dict[str, dict[str, float]],      # action -> h -> U
                       *, cost: float, unit: str,
                       pure_observation: bool) -> dict:
    """Returns {"status", "reason", "unit", "information_bits", "evsi", "net",
    "decision_set", "best_prior_action"}. status is "known" only when
    pure_observation is True, supports and normalization check, and every
    action has a utility for every hypothesis. Otherwise status is
    "trajectory-comparison-required" or "unknown" with a reason and no
    numeric evsi. Bits and utility are never added."""

def as_proposal_valuation(value: dict, *, horizon: float, risk: float,
                          rates: dict[str, float]) -> dict:
    """Builds a Proposal v2 'valuation' block; unknown stays unknown."""
```

The decision set is the bounded common set named by `utility`; the cost is
in utility units and excluded from both continuation values (122 §3). Nothing
here dispatches or reserves resources.

### 4.2 `src/brainos/cognition/viability.py` (S2)

```python
Model = dict      # {"id", "version", "init": {x: p}, "step": callable(x, u) -> {x': p},
                  #  "observe": callable(x') -> {y: p}}  -- trusted setup, finite support
Continuation = dict  # {"id", "version", "policy": callable(history) -> u}  -- trusted, history-based

def path_survival(model, continuation, *, belief, horizon, viable,
                  include_now: bool) -> float:
    """Exact Pr(E_H) by enumerating finite branches, carrying the
    path-history indicator. Never multiplies marginals."""

def admit(action, *, models, belief_by_model, continuations, horizon,
          viable, epsilon, include_now, budget) -> dict:
    """Returns {"admitted", "status", "witness", "worst_case", "mixture",
    "per_model", "explored"}. status is one of:
      "certified"                 some ONE continuation meets 1-eps for EVERY model
      "inconsistent-model-set"    models is empty: investigate; not safe, not admitted
      "no-certified-continuation" none of the supplied continuations certify
      "search-exhausted"          budget hit before all were checked
    Only "certified" admits. The last two never mean "unsafe".
    "mixture" (posterior-weighted bound) is reported but never decides."""
```

Admission is sound for the supplied models and witnesses and incomplete by
design: this is the model-predictive-shielding pattern (admit only when a
trusted backup continuation keeps the system recoverable) applied to a
finite model set. Authority is checked separately and first; `admit` never
grants authority.

### 4.3 `src/brainos/cognition/modelset.py` (S3)

```python
class ModelSet:
    """Finite enumerated candidates consistent with history under declared
    bounds (set membership, not probability)."""
    def __init__(self, candidates, *, process_bound, measurement_bound,
                 initial_states, regime: int): ...
    def update(self, u, y, *, config) -> dict:   # {"members", "removed", "empty"}
    def cut_regime(self, reason) -> int:          # versioned; old history retained
    def snapshot_state(self) -> dict: ...
    def restore_state(self, state) -> None: ...
```

A model is retained when some state trajectory and some disturbances inside
the bounds reproduce the history, including initial-state ambiguity (122's
stateful definition, not residual bounds). Forgetting is only by an explicit
regime cut with a recorded reason.

### 4.4 `src/brainos/kernel/purposes.py` (S4)

```python
class Purposes:
    def __init__(self, store, operators=frozenset({"operator"})): ...
    def authorize(self, purpose_id, *, utility_unit, horizon, viability: str,
                  constraints: list[str], issued_by) -> dict   # operator only
    def revise(self, purpose_id, *, issued_by, **fields) -> dict  # operator only; new version, journaled
    def get(self, purpose_id, version=None) -> dict
```

`viability` and `constraints` are names resolved by trusted setup to
predicates (demo supplies cyber predicates). Records are data; no code is
loaded from them. A Proposal v2 `purpose` must resolve to an authorized
purpose version, else `Refused`. Learning code receives a read-only view.

### 4.5 Evidence fields (S4) and instruments (S5)

Optional fields on `comm-observation` (`Exchange._observe`) and on
`KnowledgeBase.consolidate`: `event_time` (when the external event occurred,
`None` = unknown), `collected_at` (existing `observed_at`), `config` =
`{"id", "version"}`. Missing values stay `None`; adapters must not fabricate
them (109).

```python
class Instruments:   # src/brainos/capabilities/instruments.py
    def __init__(self, runtime, configurations: dict[str, dict], *, target): ...
    def current(self) -> dict                         # {"id", "version"}
    def configure(self, config_id) -> dict            # governed "effect" op; permit, cap, fail_cost=cap, journaled
    def tag(self, receipt) -> dict                    # attaches current config to a primitive receipt
    def snapshot_state(self) / restore_state(state)
```

## 5. Dependencies on the in-flight work

| In-flight work | What this plan needs from it | Slices blocked |
| --- | --- | --- |
| 123 foundation (merged in main; originally `refactor/engine`) | Store query/indices, `Budgets.retire/fund`, decisions-from-cycle-record, parity digest | S4 onward (anything touching Store records or the Observatory). S0-S3 are pure and can start now |
| 124 arbitrary-interruption recovery | A continuation-owner registration path that survives arbitrary cuts; S4/S5 add owners (`Purposes`, `Instruments`, `ModelSet` instances, S6 experiment state) | S4 persistence, S5, S6 restart arm |
| Engine service extraction (`agent/services`) | Stable service seams (Treasury pattern) instead of `Engine` methods; S5/S6 should not edit `observatory_server.py` before it lands | Any live-Observatory wiring; S6 stays a standalone demo fixture until then |
| 125 scaffolding audit | Classification of mechanisms this plan would extend: `complement.lookahead_affinity`, `ResearchService` VOI gate, `Regulator.select_joint`, `knapsack_reference`, Goal-0 | S7 (do not extend anything 125 marks for isolation or removal) |
| 126 discovery to competence | Forest competence adapter, versioned competence, concept→Forest connection, many-encodings world (R28) | Abstraction claims in S6, all of S7 and S8 |

The order below originally avoided overlapping write scopes with those branches; current work on main uses doc 128 ownership: S0-S3
add new files under `src/brainos/cognition/` and `tests/` only.

## 6. Vertical slices

Each slice lists scope, acceptance tests (must exist and pass), the
evidence gate that decides it and what falsifies it. "Engineering" means a
test suite decides it; "research-gated" means a predeclared experiment does.

### S0 — Conformance tests for invariants 122 assumes already hold (engineering)

- **Scope.** `tests/test_doc122_conformance.py` only.
- **Tests.**
  1. For every priced `governed()` call site in `src` (section 8, C2), a
     callback that raises *after* doing work leaves `spent > 0` or the site is
     documented as validation-before-work. Today two priced `src` sites pass
     no `fail_cost` (`ecology/structure.py:spawn_cell`, `retire_cell`); a third,
     `cognition/activities.py:import_competence`, is unpriced (cap 0).
  2. `Budgets.audit` balances after funded, carved, retired and failed paths.
  3. Unknown value round-trips as unknown through `candidate`, `Regulator.select`,
     Proposal v2 and `proposal_net` (never 0, never negative).
  4. `ForestDevelopment.step` overrun: when the excess hold is refused,
     `flops_unfunded` increases and a `development-overrun` event exists
     (documents C2's second half rather than hiding it).
  5. Observer reads (`_present`, telemetry) never change the next cycle record
     (extends doc 123's split; uses its parity harness).
- **Gate.** All tests pass on integrated main; any failure becomes a defect
  report and a separate fix, not a test edit.
- **Falsification.** Not applicable; finding a violation is the useful outcome.

### S1 — Finite probe value in `src` (engineering)

- **Scope.** New `cognition/inquiry.py` (4.1); tests. No caller changes.
- **Tests.**
  1. Reproduce doc 120 exactly: perfect irrelevant observation 1 bit, EVSI 0;
     decision-relevant 1 bit, EVSI 0.5; net 0.4 at cost 0.1; noisy sensor IG 0,
     EVSI 0.
  2. EVSI equals the value from exhaustive enumeration of
     observation-contingent policies (port of the 120 check).
  3. Property tests (Hypothesis, already a test extra) on random finite
     problems: EVSI ≥ 0 for pure observation (value of free information for an
     expected-utility maximizer); EVSI ≤ EVPI; IG = 0 implies EVSI = 0;
     invariance to relabeling actions and hypotheses.
  4. `pure_observation=False`, unnormalized inputs, missing utilities → no
     numeric EVSI, explicit status and reason.
  5. `as_proposal_valuation` output validates under `validate_proposal_v2`;
     unknown stays unknown.
- **Gate.** All pass; numbers in test 1 match doc 120's report exactly.
- **Falsification.** Any negative EVSI, any mismatch with enumeration, or any
  path that adds bits to utility rejects the slice.

### S2 — Finite trajectory viability and robust admission (engineering, finite)

- **Scope.** New `cognition/viability.py` (4.2); tests.
- **Tests.**
  1. Doc 120 counterexample: joint survival 0.8, product of marginals 0.81;
     at threshold 0.805 `admit` refuses where a marginal product would admit.
  2. **Quantifier order.** A two-model example where each model has its own
     certifying continuation but no single continuation certifies both: status
     `no-certified-continuation`. Adding a common continuation flips it to
     `certified` with that witness.
  3. Empty model set → `inconsistent-model-set`, not admitted, and not reported
     as safe or unsafe.
  4. Budget exhaustion → `search-exhausted`, distinct from refusal.
  5. Mixture bound above threshold with worst case below → not admitted;
     both numbers reported.
  6. `include_now` changes the result exactly as the 120 convention says.
  7. Continuations receive histories only (a test continuation that reads a
     latent state raises).
- **Gate.** All pass.
- **Falsification.** Any admission without a single witness valid for every
  model, or any use of marginal products, rejects the slice.

### S3 — Bounded-error model sets (engineering, finite)

- **Scope.** New `cognition/modelset.py` (4.3); tests; feeds S2's `models`.
- **Tests.**
  1. A finite family where a model is excluded only through initial-state
     ambiguity (residual-only check would keep it).
  2. Measurement outlier beyond bound → `empty=True`; S2 then refuses with
     `inconsistent-model-set`.
  3. Drift: after a declared regime cut the set repopulates; history before
     the cut is retained and replayable.
  4. Snapshot/restore round trip is exact.
  5. Set membership and probability stay separate: no probability field.
- **Gate.** All pass.
- **Falsification.** Silent forgetting, or an empty set treated as certainty.

### S4 — Authorized purposes and evidence time/configuration (engineering)

- **Prerequisites.** 123 merged; 124's owner registration available.
- **Scope.** New `kernel/purposes.py` (4.4); optional fields on
  `Exchange._observe` and `KnowledgeBase.consolidate` (4.5); Proposal v2 purpose
  resolution behind a flag; continuation owner for `Purposes`.
- **Tests.**
  1. Non-operator `authorize`/`revise` → `Refused`; revisions journaled with
     versions; learning code has no write path (import/attribute check).
  2. Proposal v2 with an unknown or stale purpose version → `Refused`.
  3. Old records without new evidence fields load and stay `None`.
  4. Two observations of one event collected at different times join on
     `event_time`, not on `collected_at`.
  5. Parity digest unchanged with the flag off; checkpoint/restore preserves
     purposes.
- **Gate.** All pass; parity unchanged.
- **Falsification.** Any learned component able to change a purpose,
  viability predicate or constraint.

### S5 — Adaptive instrumentation (engineering mechanism; benefit research-gated)

- **Prerequisites.** S1, S4.
- **Scope.** New `capabilities/instruments.py` (4.5) in `src`; a demo fixture
  `demo/instrumentation_fixture.py` with cyber-flavoured configurations
  (e.g. log verbosity or sampling rate on a synthetic host) whose likelihoods
  differ and whose maintenance cost is charged per cycle.
- **Tests.** Configuration change requires a permit and is charged with
  `fail_cost=cap`; every primitive receipt carries the configuration version;
  restore preserves the configuration; S1 values a probe under the
  configuration's own likelihood.
- **Evidence gate.** Fixture with a configuration-choosing arm (S1 valuation)
  against the best fixed configuration chosen on pilot worlds, at matched total
  cost including configuration and maintenance. Predeclare the decision-quality
  endpoint and seeds before running.
- **Falsification.** If the choosing arm does not beat the best fixed
  configuration outside its paired interval, instrumentation stays off by
  default and the result is reported as negative.

### S6 — Integrated unfamiliar-capability experiment (research-gated)

Engineering checkpoint: [143](143-relational-capability-acquisition.md) now runs
bounded finite relational acquisition, S2 admission, qualification, artifact
delivery and model-free recipient execution. A real local proposal pilot and its
recorded replay pass the same finite cases, without a demonstrated advantage
over the structural arm. This does not close the comparative/evidence/recovery
requirements below.

- **Prerequisites.** S1-S5; 123 and 124 merged (restart arm); service
  extraction landed before any live wiring. Abstraction claims additionally
  need doc 126's many-encodings world.
- **Scope.** A new demo fixture (successor to `demo/epistemic_transfer.py` and
  `demo/cognitive_slice.py`) and a new preregistration document. No change to
  the frozen fixtures.
- **World.** Several unfamiliar mechanisms appear as newly registered
  primitives with no outcome model and **no anomaly**; independent versioned
  sources, some copied, some stale; hidden assessment cases beyond renaming;
  one effect that is unidentifiable from permitted actions; one case that
  drives the model set empty; one case with no certified continuation;
  a policy change mid-run.
- **Loop under test.** Encounter → structured question proposal (enumerated
  over registered primitive × configuration × hypothesis, not a supplied
  template) → local and documentary evidence → S3 model set → S1 probe choice
  → S2 admission → act → retain an artifact (`kernel/artifacts.py`) → new cases.
- **Arms.** raw; supplied-workflow; caching; no-retention; matched-cost
  challenge; full. Same primitive library, information interface and cost
  ceilings; semantic-model access identical (none, unless Q1 changes that).
- **Primary endpoint (freeze before data).** Paired difference in evaluator
  utility per opportunity on hidden cases, full minus best of {caching,
  supplied-workflow}, with declared cost conversion; world-level bootstrap.
  Correct abstention on the unidentifiable and uncertifiable cases is scored as
  a correct outcome.
- **Engineering gates inside the run.** No dispatch without authority; every
  admitted risky action has a `certified` witness; empty model set always leads
  to investigation or conservative authorized handling; ledger audit balanced;
  restart arm matches uninterrupted run.
- **Falsification.** If full is not better than caching or supplied-workflow
  outside the frozen interval, "inquiry helps" is not supported at this scope;
  publish it, keep the mechanisms opt-in, do not tune on the evaluation worlds.
  If any engineering gate fails, the utility result is void (114).

### S7 — Net-value developmental acceptance and held-out transfer (research-gated)

- **Prerequisites.** 126 competence adapter; 125 classification; D4/D5 design
  from doc 99.
- **Scope.** Opt-in acceptance rule for `Organization.trial` / `DevelopmentLoop`
  that converts the loss delta to utility units under a declared conversion and
  subtracts transition (`SPAWN_COST`, `RETIRE_COST`) and maintenance costs once;
  optional held-out directional transfer estimator beside
  `lookahead_affinity`. Legacy margin rule unchanged and remains the control.
- **Tests.** Transition cost counted exactly once across trial and commit;
  matched continuation still trained; held-out transfer uses batches disjoint
  from the step batch.
- **Evidence gate.** On fresh worlds of the doc 67/89 families (beneficial
  sharing, null interference, inseparable), the net rule versus the legacy
  margin rule: fewer harmful divisions retained and no loss on separable worlds
  at matched compute.
- **Falsification.** If the net rule retains no fewer harmful divisions or
  loses utility on separable worlds, keep the legacy rule.

### S8 — Bounded procedures with counterexample-guided refinement (mixed)

- **Prerequisites.** S4, S6 artifacts; 126.
- **Scope.** `capabilities/procedures.py`: procedures as finite compositions of
  registered primitive/skill names with guards from registered predicates;
  each carries applicability, termination bound, authority scope and recovery
  owner; a counterexample store; qualification via `governed_job` receipts.
- **Tests.** Grammar cannot name unregistered operations; a procedure cannot
  widen its authority; every refinement rechecks all stored counterexamples
  and held-out cases; a passing finite set is reported as finite coverage only.
- **Evidence gate.** Qualified procedure versus repeated deliberation on
  recurring S6 tasks: lower total cost including synthesis, verification and
  maintenance at equal outcome.
- **Falsification.** Savings do not exceed synthesis plus maintenance → keep
  deliberation.

### S9 — Governed semantic proposer (owner decision; research-gated)

Only if the owner answers Q1 yes. A semantic model becomes a governed
primitive whose outputs are data (questions, candidate hypotheses), never
authority or code. Record model id/version, prompt digest and cost; evaluate
retained performance with access removed (122 §5). Every S6 arm then gets
identical access.

### Not scheduled (doc 122 marks optional)

Bayesian nonparametrics, causal abstraction maps, information bottlenecks,
hysteretic split/merge, Hawkes arrival models, mode-dependent Lyapunov
analysis, general belief-space planning, continuous-state reachability. Each
needs a concrete workload and a simpler-alternative comparison first.

## 7. Standard formulations and libraries checked

Checked against abstracts and search summaries during this session, not full
texts. Theorem numbers and complexity statements below are as reported by
those sources and remain unverified here.

| Doc 122 method | Standard formulation | Library worth using | Use in this plan |
| --- | --- | --- | --- |
| Causal identification | Shpitser-Pearl ID algorithm: repeated do-calculus rewrites of \(P(y\mid do(x))\) in semi-Markovian graphs, with a hedge criterion when unidentifiable; a later note corrects one corollary ([y0 paper](https://arxiv.org/abs/2508.03167), [y0 ID source](https://y0.readthedocs.io/en/stable/_modules/y0/algorithm/identify/id_std.html), [when ID fails](https://arxiv.org/html/2307.03750v1)) | y0 (identification), Ananke (graphical models, identification, estimation) ([Ananke](https://arxiv.org/pdf/2301.11477)) | Optional test extra to cross-check S6 hypothesis records' identification status. Not imported by `src` |
| Interventions needed for structure | With singleton interventions N−1 experiments suffice; with simultaneous randomization about log₂N+1, worst case; with hidden confounders a survey reports N interventions ([Eberhardt, Glymour, Scheines](https://www.cmu.edu/dietrich/philosophy/docs/glymour/eberhardtglymour2004.pdf), [survey](https://arxiv.org/pdf/2309.09416)) | — | Supports 122's warning that interventions do not guarantee identification; S6 includes an unidentifiable case |
| Unknown parameters in the state | Bayes-adaptive POMDP: Dirichlet counts added to the state, belief over parameters ([Ross et al., JMLR 2011](https://www.jmlr.org/beta/papers/v12/ross11a.html)) | pomdp_py (POMCP, PO-UCT, exact value iteration) ([repo](https://github.com/h2r/pomdp-py), [paper](https://arxiv.org/abs/2004.10099)) | Matches 122 §1's qualification. pomdp_py only as an optional reference solver for small S2/S6 cases |
| Probe value | Bayesian experimental design maximizes expected utility of data; EIG is the common special case ([Rainforth et al. 2024](https://arxiv.org/abs/2302.14545)) | — | S1 uses decision-theoretic EVSI with information gain reported separately, as 122 requires |
| Constrained control | Constrained MDP: occupation-measure LP and Lagrangian dual ([Altman 1999](https://www.routledge.com/Constrained-Markov-Decision-Processes/Altman/p/book/9781315140223)) | — | Not used directly: 122 asks for a trajectory chance constraint, not an expected-cost constraint |
| Trajectory chance constraint | Chance-constrained POMDP with execution risk over the whole policy branch; RAO* forward search with admissible risk heuristic ([Santana, Thiébaux, Williams 2016](https://ojs.aaai.org/index.php/AAAI/article/view/10423)) | — | S2's path-history survival is the finite exact version; RAO* is the scaling route if S6 needs it |
| Common policy across models | Multi-model MDP: one policy for several models, at least NP-hard; non-rectangular robust MDPs NP-hard; rectangular sets are tractable but conservative ([Steimle et al.](https://optimization-online.org/?p=14995), [Su and Petrik](https://proceedings.mlr.press/v216/su23a/su23a.pdf), [RMDP review](https://arxiv.org/pdf/2404.00940)) | — | Justifies S2's sound-but-incomplete witness check instead of synthesis; confirms 122's point that \(\forall M\exists\pi_M\) is weaker |
| Robust continuation | Viability kernel (Aubin) is generally intractable; backup-policy safety filters and model-predictive shielding admit an action only when a backup keeps the state recoverable ([backup CBF](https://arxiv.org/html/2511.13499), [MPS](https://arxiv.org/pdf/1905.10691), [robust MPS](https://arxiv.org/pdf/1910.10885)) | — | S2 adopts the MPS pattern over finite model sets |
| Bounded-error identification | Set-membership estimation: feasible parameter set consistent with data and bounds; outliers can make it empty ([Milanese and Vicino 1991](https://portal.mardi4nfdi.de/wiki/Publication:1181563), [Milanese and Taragna](https://ladispe.polito.it/corsi/Seminar/c3l04/material/MiTa05.pdf)) | — | S3 |
| MDL | Two-part code \(L(M)+L(D\mid M)\) is crude MDL; refined MDL uses universal codes such as NML ([Grünwald tutorial](https://arxiv.org/abs/math/0406077), [MDL revisited](https://arxiv.org/pdf/1908.08484)) | — | Scorer for finite discrete concept families; compare against ConceptRefiner's current criterion (C1) |
| Counterexample-guided policies | CEGIS: inductive synthesizer plus checker producing counterexamples ([Solar-Lezama](https://people.csail.mit.edu/asolar/papers/Solar-LezamaJB08.pdf)) | SMT solvers exist but are unnecessary for a finite grammar | S8 enumerative CEGIS over registered names |

No library is recommended for `src`. The finite problems in S1-S3 are small
enough for exact enumeration, and exactness is what makes their tests
decisive. DoWhy and CVXPY-style stacks are not recommended: estimation and
continuous convex control are not where the gaps are.

## 8. Conflicts and corrections found

| ID | Conflict | Evidence | Recommended resolution |
| --- | --- | --- | --- |
| C1 | 122 §3 prescribes \(J_{\rm MDL}\) in consistent bits/nats; `ConceptRefiner` selects by held-out MSE plus `complexity_cost` per extra concept, in outcome units | `cognition/concepts.py:ConceptRefiner.refine`, `_heldout_mse` | Describe the current rule as a penalized held-out criterion, not MDL. Add an MDL scorer as a rival, keep both |
| C2 | 122 §5 "failed attempts remain paid after rollback" is not universal in code. `governed(fail_cost=None)` releases the whole hold. Priced call sites without `fail_cost`: `ecology/structure.py:spawn_cell` (line 58) and `retire_cell` (95), `demo/observatory/devops.py` (22, 301), `demo/communication_slice.py` (74). Also `ForestDevelopment.step` records compute above the cap as `flops_unfunded` when the extra hold is refused: work happened but is not spent in the ledger | AST scan of `governed()` calls; `ecology/forest_development.py:ForestDevelopment.step` | Either qualify 122's sentence ("when work started") or require explicit `fail_cost` at priced sites. S0 test 1 decides which sites fail before work; treat unfunded overrun as a reported invariant exception |
| C3 | 122's invariant says "issued minus exported". `Budgets` has no export: `carve` moves units inside a subtree and `audit` checks `available + spent + held = capacity`, where `fund` raises capacity | `kernel/resources.py:Budgets.carve/fund/audit` | Define "exported" (e.g. carve to another root or principal) or drop the term from 122 |
| C4 | `ResearchService.value` is named value of information but computes calibration × aggregated requester gain − cost − maintenance; it is not 122's \(V_{\rm probe}\), and subtracting maintenance there double-counts if a requester's gain is already net | `cognition/epistemic.py:ResearchService.value`, module docstring | Document it as a calibrated demand heuristic; do not cite it as EVSI; S1 supplies the 122 quantity |
| C5 | 122's \(T_{ij}\) is an expected absolute loss change on held-out data; `lookahead_affinity` is the ratio \(Z_{ij}/Z_{ii}\) from one full-batch step, with \(Z_{ii}\) measured on the batch it stepped on, and `DevelopmentLoop.measure` acts on a single sample below 0 | `ecology/complement.py:lookahead_affinity`, `cognition/development.py:DevelopmentLoop.measure` | S7 adds a held-out estimator beside it; keep the current one as control |
| C6 | 122's \(V(d)\) counts transition costs once inside the decision. `Organization.trial` accepts on loss margin only; spawn/retire costs are charged at commit but never enter acceptance; maintenance is unpriced. The matched trained continuation is correct | `ecology/organization.py:Organization.trial`, `ecology/forest_development.py:ForestDevelopment._commit` | S7 |
| C7 | 122 §6 compares \(C_\epsilon(\mathcal T\mid K)\) with \(C_\epsilon(\mathcal T\mid\varnothing)\); doc 113's cumulative endpoint compares FULL with ADAPTIVE-ACTIVE, a stronger control | 122 §6; 113 "Endpoints" | Report both; doc 113 governs adoption |
| C8 | 122 §5 admits governed semantic models; the program's earlier stance is "no LLM bolt-on" (doc 20) and every pilot so far excludes one (121 transfer). `src` has zero dependencies | 122 §5; 121 transfer "There is no LLM" | Owner decision (Q1) before S6 freezes its arms |
| C9 | 122 §2/§5 require event time, collection time and configuration on evidence and joins by event time. Exchange stores only `observed_at` (collection, cell clock); KB stores `cycle` and `epoch`; nothing stores configuration | `ecology/exchange.py:Exchange._observe`, `cognition/epistemic.py:KnowledgeBase.consolidate` | S4 |
| C10 | 122 §4 concurrency constraint \(\sum_j B_{ij}c_{ij}\le C_i\) now has an opt-in handler-capacity counterpart; default remains serialized | `ecology/scheduler.py:Scheduler.step_jobs`, `cognition/activities.py`; doc 142 | Qualify S6 with explicit capacities; handler slots do not measure physical compute |
| C11 | Two documents share number 121 (`121-integrated-epistemic-transfer.md`, `121-migration-phase-execution.md`), against the index's numbering rule; 122 links both | `docs/current/` listing, 00 "Rules" | Index note explaining the collision; no rename (frozen-name rule) |
| C12 | STATUS names doc 99 D2 as next; 122 §6 names a different next experiment | STATUS "Current Phase"; 122 §6 | Owner decision (Q2) |

C2 and C3 are the only ones touching the trusted ledger. Neither shows an
unbalanced audit; both show that 122's sentence is stronger than what the
code guarantees.

## 9. Open questions for the owner

- **Q1. Semantic models (resolved for S6).** The owner selected a local proposal
  provider alongside structural controls; see 140. Original question: may a
  governed language model act as a proposal
  primitive (questions and hypotheses as data, held constant across arms), or
  must question generation stay structural enumeration? This decides S9 and
  how ambitious S6's "unsupplied question" can be.
- **Q2. Next experiment.** Does S6 (122's unfamiliar-capability loop) replace
  doc 99 D2 as the next research gate, run beside it, or wait for D2/D3 via
  doc 126?
- **Q3. Ledger wording.** Should "failed attempts remain paid" become a hard
  rule (explicit `fail_cost` at every priced site, unfunded overrun forbidden
  or pre-reserved), or should 122 be qualified to match the current semantics?
- **Q4. Purposes in `kernel`.** Is an operator-only `Purposes` record in the
  kernel acceptable, or should viability predicates stay configuration only?
- **Q5. Optional research extras.** May tests depend on pinned optional
  packages (y0, pomdp_py) for cross-checks, given `src` stays dependency-free?
- **Q6. Cyber role.** Should S5/S6 use cyber-flavoured synthetic worlds in
  `demo/` from the start, or a domain-neutral world first with a cyber
  variant later?

## 10. What this plan does not claim

No mechanism here is implemented, measured or validated. The slice gates
are proposals to freeze before data. Passing S0-S5 would establish finite,
exact calculators and records, not open-world discovery, causal discovery,
general robust control or cumulative intelligence. Library and literature
statements are from abstracts and summaries checked in this session.
