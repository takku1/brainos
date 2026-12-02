# 107 BrainOS 3 architectural reconciliation audit

Status: architectural study, 2026-12-02. Baseline:
`9921573db20c1b2817c17b0f7d9e8042b47a36bf`. Recommendation: consolidate
contracts and ownership incrementally; retain the trusted kernel and
scientific comparison paths. A replacement organism, new mandatory
controller and package version bump are not authorized by this study.

Follow-up: the user accepted the working direction and authorized
M0/M1 after this study. [116](116-m0-m1-contract-repairs.md) records the
baseline preservation and A03/A04 repairs. Findings and review verdicts
below describe the original audited revision, not a new failing run.

## Study outputs

| Requested output | Document |
| --- | --- |
| Current-state architectural audit | This document |
| Research-to-architecture traceability | [108](108-brainos3-research-traceability.md) |
| Unified architecture proposal and ontology | [109](109-brainos3-unified-architecture.md) |
| Module, state ownership and dependency map | [110](110-brainos3-ownership-and-dependencies.md) |
| Staged migration and preservation plan | [111](111-brainos3-migration-plan.md) |
| Retain, consolidate, isolate or remove decisions | [112](112-brainos3-mechanism-disposition.md) |
| Integrated lifetime benchmark specification | [113](113-brainos3-lifetime-benchmark.md) |
| Criteria for accepting or rejecting consolidation | [114](114-brainos3-decision-criteria.md) |

[ADR 0009](../adr/0009-proposed-cognitive-economy-consolidation.md) was
**proposed** at the study baseline; its subsequent acceptance is recorded
in that ADR and doc 116. ADRs 0001-0008 remain authoritative within
their accepted scopes. "BrainOS 3" is the study's name; the existing
Rev3 execution architecture already supplies part of the proposed model.

## Scope and evidence quality

All 63 Python files in `src/` were inventoried by AST, including package
initializers, experiment runners and optional Spiral. There are 90
`test_*.py` files. Detailed reading followed governance, budgets, staged
activities, scheduler, population development, acquisition, concepts,
research, communication, valuation, retained memory and their principal
Observatory adapters. Historical positive, negative, withdrawn and
inconclusive results are indexed in [108](108-brainos3-research-traceability.md).
This is comprehensive boundary reconciliation, **not a line-by-line
correctness or security certification of every file**.

The source inventory and two executed contract probes are under
`results/brainos3-study/`. No running process, live store, scientific
fixture, accepted ADR or implementation source was changed. The
639-test pass recorded during the preceding work applies to this
unchanged source baseline; the suite was not rerun for this documentation
study. Historical scientific experiments were read, not independently
rerun. The new probes completed with exit 0 by detecting the expected
defects, not by demonstrating corrected behavior.

## Actual execution and ownership

```mermaid
flowchart TD
  Engine[Demo Engine transition] --> Forest[Forest training and neural population]
  Engine --> Research[FrameworkServices paid validation research]
  Engine --> Dev[ForestDevelopment window]
  Dev --> Trial[Organization trial workspace and DevelopmentLoop]
  Trial --> Commit[Structural commits and weight restore into Forest]
  Engine --> Discovery[Separate Estate discovery learner]
  Engine --> Bridge[Runtime companion Cell bridge]
  Bridge --> Scheduler[Existing Scheduler periodic ticks]
  Research --> Activities[Activities summary jobs on the same Scheduler]
  Research --> Exchange[Charged epistemic deliveries]
  Forest --> Kernel[Store Authority Budgets]
  Dev --> Kernel
  Discovery --> Kernel
  Activities --> Kernel
  Exchange --> Kernel
```

The diagram describes call paths, not one common cognitive policy.
Evidence: [Engine cycle](../../demo/observatory_server.py#L664),
[development adapter](../../demo/observatory/development.py#L27),
[discovery sidecar](../../demo/observatory/discovery.py#L30),
[FrameworkServices](../../demo/observatory/framework.py#L37).

Forest owns live TinyNets. Under ADR 0008, Organization is a per-window
copy used to try changes, not a second authoritative live population.
Scheduler owns executable Cell attachments. Its companion Cells contain
network descriptors and operational state, not the TinyNet weight
arrays: see [runtime_bridge](../../demo/observatory/runtime_bridge.py#L44).
Consequently, staged Activities competence commits do not yet version
the actual live Forest learning path.
Forest learning is explicitly synchronous in
[forest.py](../../src/brainos/ecology/forest.py#L7); periodic companion
ticks do not establish asynchronous neural learning.

## Findings

Labels distinguish blockers for the proposed consolidation from optional
design improvements. A historical open gate is not presented as a newly
reproduced defect.

| ID | Finding and evidence | Disposition |
| --- | --- | --- |
| A01 | **blocking, P0:** whole-organism continuation remains uncertified. [Doc 97](97-cross-system-correctness-audit.md) records changed clocks, companion ticks and reserves after restore. Current [checkpoint assembly](../../demo/observatory/persistence.py#L74) and [restore](../../demo/observatory/persistence.py#L153) span JSON state and the Store; a common durable cut has not been established. | Retain the historical failure; require new continuation evidence before promotion. The old exact deltas were not remeasured on this commit. |
| A02 | **blocking, P0:** there is no demonstrated atomic lifecycle transaction spanning Forest, Scheduler, Activities, router, Exchange generations and archives. [ForestDevelopment._commit](../../src/brainos/ecology/forest_development.py#L248) applies multiple mutations, and [router reconciliation](../../demo/observatory/development.py#L88) follows separately. [Doc 97](97-cross-system-correctness-audit.md) already identifies the global gap. | Design one transition owner and recoverable intent/receipt boundary; do not solve it by duplicating registries. |
| A03 | **blocking, P0 for callable failure accounting:** [governed](../../src/brainos/kernel/governance.py#L87) references `result` after `do()` raises when `fail_cost` is callable. An isolated real Runtime probe raises `UnboundLocalError`, leaving 10 FLOPs held, 0 available and 0 spent. The conservation audit reports balanced. | Fix and add a failing-before/passing-after regression before relying on this API branch. A repository search found no callable failure-cost caller in current source/demo/tests; this is not evidence of a live leak. |
| A04 | **blocking, P1 for joint economic selection:** [Regulator.select_joint](../../src/brainos/cognition/regulation.py#L211) keeps only the highest-net candidate per conflict before the knapsack. With budget 5, alternatives of net 10/cost 10 and net 9/cost 5 return no operation, although the latter is feasible. | Preserve all nondominated feasible alternatives with an at-most-one-per-conflict constraint; prove against exhaustive small cases. No full-organism selector claim may rest on the present helper. |
| A05 | **fyi:** the requested unknown-value distinction already exists in [valuation.candidate](../../src/brainos/ecology/valuation.py#L48). [Regulator.select](../../src/brainos/cognition/regulation.py#L244) can admit bounded unknown non-growth trials. But [DevelopmentLoop.step](../../src/brainos/cognition/development.py#L219) uses pressure priority and operation-specific trials, not the common expected-purpose contract. | Extend and connect the existing contract. Do not create a second generic proposal system. |
| A06 | **fyi:** live discovery is a separate Estate learner on a dedicated `units` budget. Its concepts are not the Forest's action representation. [DiscoveryMixin](../../demo/observatory/discovery.py#L30) and [ADR 0008](../adr/0008-measured-development-in-the-live-demo.md). | A bounded interoperability experiment must demonstrate useful influence before shared control. ARI is an operator diagnostic. |
| A07 | **fyi:** live ResearchService disables VOI gating and automatic change detection, uses one trusted validation callback and creates summary jobs. [FrameworkServices initialization](../../demo/observatory/framework.py#L43). Exchange deliveries record receipt and lineage; they do not train recipients. Directory learning is used by the [synthetic fixture](../../demo/communication_directory.py), not as an autonomous live consultation policy. | Distinguish available infrastructure, configured behavior and scientific efficacy. |
| A08 | **optional:** retention ownership is distributed across KnowledgeBase, SkillRegistry, ConceptRefiner, DevelopmentalMemory, Forest/archive records and Activities competence. Their payloads, epochs and lifetimes differ for valid reasons. [Ownership map](110-brainos3-ownership-and-dependencies.md). | Common identity/dependency envelope with typed owners, not one universal mutable knowledge store. |
| A09 | **fyi:** resource vectors are supported, but finite shared funding is optional in [Runtime.open_forest](../../src/brainos/app/runtime.py#L95), discovery's units are separate, and the live [_fund](../../demo/observatory_server.py#L547) creates new budget roots carrying reserves. [ForestDevelopment](../../src/brainos/ecology/forest_development.py#L218) records possible unfunded overruns. | Use strict declared resource ceilings and lifetime issuance reconciliation in new comparisons; per-root balance does not certify a common finite lifetime pool. |
| A10 | **fyi:** the seed integers 800-807 occur in both [Cyber-1a](75-evidence-cyber1a-emergence.md) and [Plato's Key](105-platos-key-application.md). The latter's "never used before" wording is too broad at repository scope. | Preserve records; qualify freshness by generator, protocol and namespace, and audit all spent/sealed pools before a new manifest. Reusing an integer in a different generator does not itself prove test leakage. |

## Architecture implications

The proposal's central direction is warranted as a study: there are
multiple policy and persistence boundaries to reconcile. Its claim that
the common ontology and unknown-value semantics must be invented from
scratch is not supported. Rev3 Activities, valuation candidates,
governed jobs, concepts and source research already contain much of
that vocabulary and machinery.

The epistemic trap is supported by doc 100's acquisition diagnosis,
but the required remedy is not established. Raw-context acting, bounded
exploration, uncertainty about distinctions and longer information
horizons are competing hypotheses. A new mandatory curiosity module
would be premature. Likewise, "cumulative intelligence" is a research
endpoint, not the name of an implemented subsystem.

Review verdict: **request changes before adopting the proposed
architecture as an implementation requirement**. A01-A04 require
explicit engineering work and evidence; the behavioral gates in
[114](114-brainos3-decision-criteria.md) remain open. A narrow consolidation
prototype is conditionally justified. A ground-up rewrite is not.

## Reproducing the new observations

The preserved local script
`.venv\Scripts\python.exe results/brainos3-study/architecture_probes.py`
exercises A03 with a fresh isolated Store and A04 with real candidate
and regulator code. The JSON records the observed state and scratch DB.
These artifacts are ignored by Git under current repository policy.
The source conditions and exact examples above are sufficient to
reconstruct regressions when repairs are authorized.

## Documentation consolidation and checks

The current implementation overview is now doc 01 and the default
README/index entry. Ten older architecture inputs/plans were archived
with compatibility entry files; the five HTML originals retain their
original bytes. Markdown archive notices and relative links were rebased
without changing the historical design content. The relocation manifest
records original paths, source revision and hashes.

The final documentation check resolved 335 local links with zero broken
targets and verified all ten archive hashes. `git diff --check` passed.
Implementation source, tests, frozen scientific documents and accepted
ADRs 0001-0008 remained unchanged by the study. Its original proposed
record did not grant implementation or live migration authority;
subsequent M0/M1 authorization is recorded separately in doc 116.
