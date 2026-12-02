# BrainOS: Discovery, Competence and Mentored Functional Fission

**Research and architectural framework | 1 December 2026 | Proposed, not validated**

## 1. Thesis

Transition from task-conditioned specialization to autonomous hierarchical knowledge discovery and functional organization, while preserving the ability to become competent at already decomposed problems. These are complementary modes, not competing architectures. A supplied task is a legitimate source of experience; it must not define the limits of what can be discovered or the boundaries of a cell.

The central hypothesis is that intelligence can acquire a distinction, establish its practical significance, develop competence, recognize the costs of continuing to support that competence, and reorganize its own execution substrate when that produces positive lifetime value. A parent may transfer knowledge and mentor a successor without surrendering its own understanding. The organizational unit is not the concept: one cell may support many concepts; one concept may require many cells.

Working terminology: **endogenous hierarchical cognitive development with mentored functional fission**. This is a synthesis, not a claim of a new established algorithm.

## 2. What is given and what must be learned

| Given by engineering | Acquired by the organism |
|---|---|
| Authorized purpose, resource limits, safety and authority | Intermediate intentions and research priorities |
| Observation schemas, primitive queries/actions, execution semantics | Useful features, entities, relationships and abstractions |
| Environmental dynamics and independent scoring | Predictive models, candidate causal mechanisms and uncertainty |
| Optional explicit tasks, demonstrations and reference materials | Transferable competencies, research methods and procedures |
| Governed lifecycle and reliable storage | Functional responsibilities, bindings and proposed structural changes |

Raw does not mean unstructured bytes only. A log schema, time, entity identifiers, and available tools are legitimate interfaces. Hidden campaign labels, evaluator state, prespecified deficiency-to-child mappings and oracle task assignments are not legitimate shortcuts in discovery experiments. External documentation may legitimately supply cybersecurity vocabulary; record whether a concept was taught, retrieved, induced or independently verified. Test discovery separately from acquisition of human nomenclature.

## 3. Two learning routes, one developmental loop

```mermaid
flowchart TD
  P[Authorized purpose] --> Q[Questions and objectives]
  T[Provided tasks and demonstrations] --> Q
  O[Raw observations and interactions] --> H[Candidate concepts and hypotheses]
  Q --> H
  H --> E[Acquire and test evidence]
  E --> M[Validated or uncertain world model]
  M --> C[Practice and verify competence]
  C --> A[Perform concurrent activities]
  A --> R[Measure outcomes, contention and transfer]
  R --> D{Which remedy has value?}
  D -->|Refine knowledge| H
  D -->|Continue or improve practice| C
  D -->|Delegate or reorganize| F[Governed developmental trial]
  F -->|Accept or reject| A
  R --> K[Consolidate and retain evidence]
  K --> H
  K --> F
```

The top-down route starts with purpose, an explicit task or a discrepancy. The bottom-up route starts with data regularities, surprises, and relationships. Their convergence is not a fixed hierarchy: hypotheses guide further observations, observations correct hypotheses. Provided tasks can seed knowledge that later transfers into discovered problems. Newly discovered phenomena can generate provisional objectives, not automatically new reward functions or permissions.

The loop is asynchronous. A cell can handle ordinary operations while another activity investigates an uncertain phenomenon. A discovery can be recorded without training; an existing skill can be reused without new research; a learned concept can remain shared without any structural change.

## 4. Representation and discovery

Maintain a revision-capable world model with separate records for observations, entities, concepts, relations, hypotheses, capabilities and procedures. A concept record contains a stable identity, membership or predictive model, scope/context, evidence references, confidence, version and relationships. Concept identities need not be natural-language labels. Human-readable descriptions are interpretations, never independent evidence.

Start with a small model class: temporal features and probabilistic predictive summaries of observed entity histories. Generate candidate distinctions through residual structure, change detection, clustering or explicit hypothesis search. Compare each against the current representation on held-out time blocks and novel combinations. Clustering alone is not understanding. Require an additional measurable consequence: improved prediction, discrimination, intervention selection, or transfer.

### Adaptive abstraction refinement

For history h and feasible authorized action a, learn z = phi(h), an abstraction useful for predicting future observations and outcomes. If histories mapped to the same z have materially different conditional outcome distributions under a, the abstraction may be insufficient. Investigate measurement error, drift, omitted state and alternative explanations before splitting the concept.

A practical candidate objective, in utility units, is:

$$V_{refine}=E[J_H(M')-J_H(M)]-\lambda^T C_{refine}.$$

Here J_H is discounted purpose fulfillment over a common horizon H, M and M' are current and candidate models, C is a vector of resource costs, and lambda converts each into utility units. Alternatively enforce separate resource constraints instead of scalarizing. Include search, verification, storage and maintenance. A complexity penalty such as description length can help rank models, but simpler prediction alone is not proof of causal structure.

Refinement may add a subtype, a new relation, an orthogonal factor, or a context-specific mechanism; consolidation may remove redundant distinctions. Prefer a graph with overlapping concepts over a mandatory taxonomy. Observational associations remain associations unless intervention evidence or defensible identification assumptions support causal claims. Preserve competing explanations when indistinguishable.

## 5. Competence acquisition and graduation

For every actionable objective track baseline performance, required adequacy, uncertainty and validation results. Learn from supplied tasks and self-proposed tasks using the same competence interface. A learned skill should have applicability conditions, a policy or procedure, completion/failure criteria, measured effects, costs, and a version. Options in hierarchical RL provide one useful model: initiation set, policy and termination condition [2].

Learning progress can identify promising practice regions [1], but must compete with purpose value and acquisition costs. Neither novelty nor prediction error alone is a reward for growth. Stochastic noise can remain surprising forever; repeated easy tasks may offer high success but little improvement.

Use independently sampled validation contexts and confidence bounds when deciding whether a skill is adequate. Graduation means the expected marginal return from additional practice is smaller than competing uses of resources, not that learning is permanently finished. Maintain cheap retrieval, monitoring and reactivation as needed. Repeated procedures may become executable artifacts rather than continuously running neural activities.

## 6. Stress as evidence, not a growth hormone

Operationalize stress as a vector of observable pressures, not a synthetic emotion or a single magic scalar.

| Pressure | Example measurement | Competing explanation/remedy |
|---|---|---|
| Demand exceeds capacity | Arrival rate, service rate, deadline misses | Scheduling, deduplication, delegation, capacity |
| Learning interference | Cross-update degradation on matched probes | Adapters, alternate updates, fission |
| Knowledge insufficiency | Persistent conditional residuals | Research, representation refinement |
| Context interference | State corruption or switching overhead | Binding isolation, cache reuse |
| Resource scarcity | Charged spend, reserves, opportunity cost | Conserve, consolidate, retire |
| Maintenance burden | Recurring retraining and retrieval expenditure | Stable skill artifact, archive, factorization |

Estimate queue pressure over a common interval as demand/capacity, retaining uncertainty and separate resource dimensions. A large ratio does not prove a need for another cell. If blocked by an unavailable sensor, duplicating a learner cannot solve that problem.

For responsibilities i and j, estimate directed transfer:

$$T_{ij}=E[L_j(\theta)-L_j(\theta-\eta\nabla L_i(\theta))].$$

Positive means the update helps j; negative indicates interference. Evaluate with fixed measurement data separate from update data, multiple contexts and realistic update sizes. Gradient cosine is a cheaper diagnostic, not an adequate substitute for outcome evidence. Affinity is directional, depends on capacity and can change [3,4]. Measure only relevant pairs using sampled probes; account for probe expenditure.

## 7. The division decision

The parent should be able to propose a bounded investigation or child-development trial when evidence suggests an existing responsibility is becoming expensive to share. A local proposal references its current activities, discovered responsibility, measurements, expected benefits, uncertainty and requested resources. An independent authorized decision path verifies eligibility and compares alternatives. The proposer is not its own evaluator.

Compare ordinary operation, scheduling change, retrieval, existing-cell delegation, shared representation, adapter, capacity expansion, skill consolidation, fission, and abstention. For remedy r:

$$V(r)=E[J_H(r)-J_H(current)]-\lambda^T(C_{transition}(r)+C_{maintenance}(r)+C_{coordination}(r)+C_{verification}(r)).$$

Count each cost once and incorporate displaced work either in J_H or as a cost, not both. Maintain resource-specific constraints and uncertainty; use bounded trials when a promising candidate is uncertain. No guaranteed preference for growth. Require prospective value, not sunk-cost recovery. Parent stress, cell size and number of concepts are evidence, not fixed division thresholds.

A useful break-even screening rule if a separate child saves s units of utility per recurring episode after all incremental running costs, and costs K utility units to develop: n*s > K. For uncertain recurring demand use discounted expected savings instead. Example, strictly illustrative: K=40, s=6 gives break-even after seven episodes. If retained shared computation would have saved more, keep the shared cell. The child may improve total economic performance even if its isolated prediction is slightly worse, provided purpose and safety requirements remain satisfied.

## 8. Mentored functional fission

The child is a candidate computational unit, not a clone that is automatically accepted and not a permanent domain label. Transfer the relevant learned competence and context while preserving validated shared assets. Compare fresh initialization, inherited weights/subspace, adapter, distillation and existing-cell delegation at equal total resource limits. Parent teaching is an experimental choice, not free or mandatory.

| Step | Required evidence or operation |
|---|---|
| Discover | A responsibility has empirical significance beyond a name |
| Diagnose | Evidence identifies a capacity, transfer, or scheduling bottleneck |
| Propose | Candidate separation, alternatives, predicted value and resource request |
| Reserve | Kernel authorizes bounded trial and identity/lineage records |
| Seed | Transfer relevant competence, examples, skill references and caveats |
| Practice | Child develops under isolated working states and governed commits |
| Mentor | Parent offers targeted examples, feedback, consultation or shared inference |
| Qualify | Independent held-out evaluation and matched continuation control |
| Transfer | Route appropriate activities to the qualified child gradually |
| Review | Measure delivered value, parent relief and ecosystem costs |
| Retain/reverse | Keep collaboration if useful; otherwise adjust, merge, archive or reject |

Mentorship must not establish permanent authority or dependence. Provenance prevents a child echoing the parent's claim from counting as independent confirmation. Record teacher version, examples, uncertainty, outcome and actual cost; allow independent challenge. Parent fallback during qualification protects continuity, but duplicate long-term maintenance must earn value. If the parent retires, outstanding mentoring dependencies must terminate or rebind. Retain failed trial evidence in contextual developmental memory without treating historical failure as a permanent prohibition.

## 9. Cybersecurity environment: meaningful but bounded

Begin with a persistent simulated estate containing entities, events, permissions, changing benign activity, overlapping latent processes, primitive observation queries, and independently measured outcomes. Begin with mechanisms simple enough to identify experimentally. Do not equate one latent process with one node. Add novel compositions, context shifts and irrelevant distractors. Supply realistic logs incrementally, not all security concepts as labels on every sample.

Illustrative (not a mandated taxonomy): a learner observes unusual access and tests whether it is legitimate variation or an adverse condition; subsequent evidence suggests two distinguishable mechanisms. It learns a verification procedure and achieves reliable results. Operational demand increases while the same learner investigates a different mechanism. A candidate child acquires the verification responsibility through transferred knowledge; the parent remains available for uncertain cases. Independently measured workload outcomes determine whether the arrangement survives.

Later permit bounded red/blue adversarial research inside the simulator using abstract interventions and defense outcomes. Generate challenging but solvable scenarios that expose blind spots, not unrestricted offensive goals. Compare against fixed and random curricula; keep external systems out of scope. POET and PAIRED are related curriculum research leads from the earlier framework, not prerequisites to this minimal slice. This document does not prescribe how to implement real-world attacks.

## 10. Concurrency and persistence

Use the existing conceptual Intention / Activity / Cell / Binding / Job distinctions. An activity may consume multiple competencies, a cell may serve several activities, and a discovery may be published to multiple activities without duplication. Binding holds activity-specific working state and competence version; knowledge and skills have independent identities. Start with serialized versioned parameter commits. Do not add a competing scheduler or population registry.

All structural changes use the trusted lifecycle and budget mechanisms. Preserve in-flight dependencies, checkpointed activities, historical evidence, and unique identities. On retirement invalidate or rebind dependent activities. Observer reads must never advance development. A failed trial releases unused reservations, retains actual expenditure and cannot block unrelated work. Test stale version commits, missing participants, restart during qualification, duplicate requests, timeout, cancellation, and independent progress.

## 11. Minimum experimental program

Audit existing interfaces before adding code. Keep the sequential six-campaign demo as a regression baseline. Build a separate minimal discovery fixture first, then integrate through existing authoritative runtime paths after gates pass.

| Gate | Minimal demonstration | Failure interpretation |
|---|---|---|
| D0 | One learner executes both supplied tasks and unlabeled observation-driven inquiries | Substrate or interface inadequate |
| D1 | Discover useful latent distinctions on held-out data | Not yet representation discovery |
| D2 | Refine/coarsen a distinction after controlled context changes | Fixed or brittle abstraction |
| D3 | Acquire reusable behavior from discovered distinctions, improve purpose outcome | Representation not actionable |
| D4 | Concurrent responsibilities produce measurable contention or interference | No demonstrated need for division |
| D5 | Mentored candidate beats matched keep/delegate alternatives at equal cost | Fission not yet justified |
| D6 | Recurrence, drift and retirement demonstrate cumulative benefit and recall | Lifetime value not established |

These are engineering/scientific dependencies, not a hard-coded developmental state machine. D0-D3 can run with one cell. D4 should include beneficial sharing and null-conflict controls. D5 must include conditions where division should be rejected.

### Comparative arms

Use a factorial design when feasible: supplied vs discovered decomposition; fixed vs adaptive organization; fresh vs transferred competence. Start with matched arms: supplied taxonomy fixed learner; discovered concepts fixed learner; discovered concepts fixed modular population; discovered concepts adaptive delegation without spawning; discovery + candidate fission fresh; discovery + candidate fission mentored. Add a competent fixed-taxonomy specialist and a conventional shared multi-task model as strong controls. Give applicable arms equal primitive tools, memory, observation access, and resource ceilings. Account for acquisition, training, evaluation, teacher, maintenance and failed trials. Equal budgets do not require identical spending. Report actual FLOPs, latency, storage and queries separately.

Environments: independent tasks, beneficial transfer, negative transfer, inseparable mechanisms, novel combinations, recurring demand, abrupt shifts and irrelevant novelty. Include an impossible-to-identify case to test calibrated uncertainty. Separate engineering and frozen evaluation seeds; preregister practical effect sizes, endpoints and paired uncertainty analysis after pilot variance estimation, not after held-out results. Avoid declaring success from one favorable run.

### Endpoints

Primary: cumulative independently scored purpose fulfillment under resource and safety constraints, with latency and cost reported separately. Secondary: predictive improvement on unseen contexts; discovery accuracy against hidden structure when identifiable (permutation-invariant matching or adjusted mutual information where appropriate); false concept splits and merges; verified reuse and forward/backward transfer; time-to-competence; parent workload relieved; teaching benefit versus self-training; child marginal contribution; false growth rate; total maintenance and archive retrieval costs. A matched no-division continuation is essential: improvement after a split does not establish that the split caused it.

A discovery result, a competence result, and an organizational result are separate claims. Report all three even when only one passes.

## 12. Implementation order and handoff

1. Reconcile current ResearchService, activity/concurrency, Forest/Organization, valuation, lifecycle and archive contracts. Confirm what is live versus fixture-only. Preserve existing valid mechanisms.
2. Specify observation, concept, hypothesis, capability and responsibility records with provenance and versioning. Use a minimal existing-compatible persistence approach.
3. Implement a small identifiable discovery fixture and fixed learner; compare against supplied decomposition. Demonstrate evidence-driven refinement and actionable skill acquisition.
4. Introduce overlapping activities and measured contention through the concurrency substrate. Measure shared learning transfer with bounded probes.
5. Implement candidate mentorship and functional division through existing governed structural operations, matched against cheaper options. No automatic split thresholds.
6. Only after independently reproduced gates, expand environmental richness, curriculum coevolution, archive recall and live integration. Preserve checkpoints and independent evaluation.

**Acceptance principle:** the organism is allowed to remain one cell if that is the best organization. It is allowed to develop many cells if they earn their existence. It must not be rewarded merely for discovery count, specialization diversity, number of cells, or human-like labels.

## 13. Research foundations and boundaries

Sources inspected in this research pass (abstracts/excerpts, not a systematic full-text review):

1. Oudeyer, Kaplan & Hafner (2007), *Intrinsic Motivation Systems for Autonomous Mental Development*. Learning progress as a driver of self-directed exploration. [Paper](https://www.cs.swarthmore.edu/~meeden/DevelopmentalRobotics/iac07.pdf). Does not establish purpose-optimal organizational growth.
2. *Constructing Abstraction Hierarchies Using a Skill-Symbol Loop* (IJCAI 2016). Relates procedural skill acquisition to representational abstraction. [Proceedings](https://ijcai.org/proceedings/2016/236). Does not establish arbitrary causal discovery from raw logs.
3. Standley et al. (2020), *Which Tasks Should Be Learned Together in Multi-task Learning?* [ICML](https://proceedings.mlr.press/v119/standley20a.html). Evidence that grouping affects resource-performance tradeoffs; not autonomous discovery of task identities.
4. Fifty et al., *Efficiently Identifying Task Groupings in Multi-Task Learning* (2021). Cross-task update effects as a grouping signal. [Google Research explanation](https://research.google/blog/deciding-which-tasks-should-train-together-in-multi-task-neural-networks/). Motivates bounded empirical transfer probes, not a proof of optimal fission.

Additional research leads to verify during implementation: causal state abstraction and bisimulation, active learning / value of information, options discovery, progressive neural networks and distillation, continual learning and contextual replay, POET/PAIRED, transactive memory, and economic metareasoning. The integrated loop, value objectives, schemas, experiment gates and mentorship protocol in this document are proposed BrainOS design choices. No new simulations were run; the current repository and live integration status were not re-audited for this document.

## Final principle

Discovery determines what is worth understanding. Practice determines what the organism can reliably accomplish. Developmental economics determines where competence should reside. Mentorship makes organizational change cumulative rather than a repeated restart. These processes form a feedback loop, not a factory for creating named specialists.
