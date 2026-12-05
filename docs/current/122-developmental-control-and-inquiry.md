# Developmental control and inquiry: consolidated AEOD reference

Motivational vocabulary is clarified in
[145](145-purpose-drives-goals-and-intentions.md): drives propose reasons to
consider work, goals specify desired states, and intentions are adopted
commitments. This clarification adds no controller or new mathematical claim.

Status: proposed mathematical/research reference, 2026-12-02. Consolidates
AEOD revision 3, the inquiry-driver draft (118) and interdisciplinary draft
(119). This clarification is not a validated architecture or complete solver.
The implemented architecture remains [01](01-architecture.md); ownership and
integration contracts remain [109](109-brainos3-unified-architecture.md)
and accepted ADRs.

## 1. Scope and reasoning corrections

The target is resource-constrained developmental dual control with revisable
causal representations, acquired capabilities and computational organization.
This is a proposed synthesis, not an established unified theory. Learning an
external system and developing the internal means of understanding and acting
on it are coupled but distinct problems.

Retain the proposed control/identification foundations with qualifications:

- Standard POMDPs specify domains and kernels. Unknown parameters can be
  included in an augmented/Bayes-adaptive state; this does not automatically
  discover arbitrary semantic variables. Belief updates are exact only
  relative to the model and exact computation.
- Some causal features are observationally identifiable under assumptions.
  Interventions can distinguish more hypotheses but do not guarantee complete
  identification with hidden confounding, limited targets or poor measurements.
  A relational edge alone is not a causal mechanism.
- Bayesian nonparametrics expands flexibility inside a specified family and
  prior, not without inductive assumptions.
- Static inspection acquires observations; it does not “query a structural
  prior.” Read-only operations can still cost resources or perturb timing.
  Simulated rollouts predict under a model; they cannot independently verify it.
- Multiple timescales are a possible approximation, not mandatory clocks.
  Urgent sensing/representation failures may need immediate attention.
- Replace numerical ratings of mathematical quality with explicit assumptions,
  falsifiable claims and observed evidence.

## 2. State, ownership and event semantics

\[
S_t=(\mathcal H_t,\Theta_t,\Xi_t,L_t),\qquad
\Gamma_{\rm ext}=(U_{\rm ext},\mathcal V_{\rm ext},\mathcal C_{\rm ext}).
\]

The four internal objects hold typed epistemic artifacts/relations,
executable competence, organizational/activity state and the trusted ledger.
Purposes and hard constraints are externally authorized. Ordinary learning
cannot revise that authority. World statements, ignorance, requirements and
competence are distinct typed views, not independently mutable databases.

Use \(h_t\) for action/evidence history and \(G^M\) for a candidate causal
graph. Actual external structure is latent and may differ from \(G^M\).
Do not introduce another authoritative graph to represent assumed truth.
Evidence carries producer, source roots, event/collection times, versions,
applicability and dependencies. Marginal confidence is not a joint distribution.

Let \(a_t=(u_t,\iota_t,d_t)\) distinguish environmental action, observation
configuration choice and internal development. Each may be a no-op.

\[
(S_t,x_t)\xrightarrow{a_t}(x_{t+1},\phi_{t+1})
\xrightarrow{O_{\phi_{t+1}}}y_{t+1}\xrightarrow{\rm update}S_{t+1},
\]
\[
x_{t+1}\sim P_{\omega_t}(\cdot\mid x_t,u_t),\qquad
S_{t+1}\sim Q(\cdot\mid S_t,d_t,y_{t+1}).
\]

These describe coupled processes, not a global atomic software step.
Development can affect latency, sensing and future feasible actions; include
those effects in environmental comparisons. Asynchronous operations require
versioned causal dependencies. Snapshot polls do not dispatch work.

## 3. Four coupled mathematical problems

| Problem class | Output | Acquired understanding or ability |
| --- | --- | --- |
| Epistemic identification | Beliefs, hypotheses and concepts | What exists, what explains observations, what remains unknown |
| Constrained control | Authorized policies and conditional assurances | Consequences of action and preservation of required function |
| Instrumental development | Qualified tools, sensing, procedures and skills | Better ways to investigate, act and reuse competence |
| Organizational development | Allocation, communication, delegation and structural changes | A demonstrably more effective distribution of work |

These are problem classes, not four software modules or permanent node roles.

### Probabilistic and causal identification

For model \(M=(G^M,\theta,\ldots)\), where tractable maintain

\[
b_t(x,\theta,M)=p(x_t=x,\theta,M\mid h_t).
\]

The fixed-model state-filter component is

\[
b_{t+1}^M(x')\propto O_{\phi_{t+1}}^M(y_{t+1}\mid x')
\int P^M(x'\mid x,u_t)b_t^M(x)\,dx.
\]

Parameter/structure uncertainty needs its own update. Changing representation
requires a justified mapping or re-inference, not copying posterior masses
between incompatible spaces. Joint factors must retain correlated evidence.

A candidate SCM specifies \(X_i:=f_i(\operatorname{Pa}_i,U_i)\).
Ideal interventions replace specified mechanisms; tool actions can have
unknown targets and side effects. Distinguish observational conditioning,
intervention distributions and individual counterfactuals, which additionally
require assumptions about exogenous state. State the intervention targets,
confounding assumptions and available identifying evidence.

### Proposal, expansion and consistency sets

\[
(q,M')\sim Q_\eta(\cdot\mid\mathcal H_t,h_t,\Gamma_{\rm ext}).
\]

Encounters, unknown affordances, incomplete relations, newly available tools,
purpose relevance and contradictions can all propose investigations.
Sustained surprise is one signal, not a prerequisite. A model may simply be
absent rather than demonstrably wrong.

Bound candidate generation and compare complexity-sensitive, held-out outcomes:

\[
J_{\rm MDL}(M;D)=L(M)+L(D\mid M).
\]

Use consistent bits/nats and count selection/search costs. A probabilistic
interpretation requires an appropriate normalizable model family/prior.
Better training fit does not establish a useful concept or causal explanation.

For bounded-error identification, define

\[
\mathfrak M_t=\{M:\exists x_{0:t},w_{0:t-1},v_{1:t}
\text{ satisfying }M,h_t,\ w_k\in W_k,\ v_k\in V_k\}.
\]

Residual bounds are a special case, not a full stateful definition.
Bayesian inference asks how probable an explanation is; set membership asks
whether it remains consistent with assumed bounds. Model drift may require
versioned regimes or justified forgetting. An empty set indicates inconsistent
models, measurements or bounds, never certainty or vacuous robust safety.

### Decision-relevant inquiry and dual control

Under a common horizon and valuation schedule:

\[
J_H^{\rm gross}(b,\pi)=
\mathbb E_b^\pi[\sum_{k=0}^{H}\gamma^k U_{{\rm ext},t+k}],\qquad
J_H^{\rm net}=J_H^{\rm gross}-\mathbb E_b^\pi[\lambda^\top C_H].
\]

Include acquisition, computation, execution, verification, retention,
retrieval, maintenance, communication, coordination and transition costs
once. If disruption is already a utility loss, do not subtract it again as
a cost. Define utility conversions or preserve a partial ordering.

For pure observation with unchanged physical state, negligible elapsed time
and comparable continuation choices:

\[
V_H(b)=\max_{\pi\in\Pi_{\rm adm}}J_H^{\rm net}(b,\pi),\qquad
V_{\rm probe}(q)=\mathbb E_{Y_q}[V_H(b^{Y_q})]-V_H(b)-C_U(q).
\]

The inquiry cost \(C_U\) is in utility units and excluded from these
continuation values. A bounded common decision set makes finite EVSI
comparisons explicit. Real inquiry can take time, change exposure/state and
alter available decisions: compare full trajectories with remaining horizon
in those cases. Dual control addresses coupled operational and learning effects.

Information gain is a diagnostic/proposal heuristic, not universal utility.
Bits and task value are different units; do not add information bonuses to
future benefit already credited. Unknown-value opportunities retain a bounded
exploration allowance and explicit uncertainty, not fabricated EVSI.

### Authorized continuation and robust trajectory constraints

Let \(E_H=\bigcap_{k=0}^{H}\{x_{t+k}\in\mathcal V_{\rm ext}\}\). Then

\[
\mathcal A_{\rm safe}(b_t)=\{a:\exists\pi\in\Pi_{\rm auth}(a),\
\Pr_{b_t}^{\pi}(E_H)\ge1-\epsilon\}.
\]

The continuation must be executable from available histories, not latent
true states. Authority is deterministic at each dispatch; an operational
chance constraint is not an allowance to bypass authority probabilistically.

For nonempty model sets, the robust requirement is

\[
\exists\pi\in\Pi_{\rm auth}(a):\
\inf_{M\in\mathfrak M_t}\Pr_{b_t^M}^{\pi,M}(E_H)\ge1-\epsilon.
\]

One common history-based policy must satisfy this bound. The weaker order
\(\forall M\,\exists\pi_M\) may silently require knowing the unknown model.
Specify initial-state ambiguity as well as uncertain dynamics. A posterior
mixture bound and a worst-case bound are distinct assurances.

Assurances depend on model containment, justified disturbance bounds,
calibration and execution. Empty/inadequate model sets require investigation
and conservative authorized handling; inaction is not automatically safe.
A bounded planner failing to find a continuation is not proof that none
exists. Preserve the path-history indicator; products of marginal safety
probabilities do not compute trajectory survival.

### Counterexample-guided policies

Generate candidates from a trusted bounded grammar. Evaluate violation
reduction and preservation of required operations, dependencies and latency.
Search for counterexamples, refine, and recheck old and held-out cases.
Passing finite cases establishes their coverage; a general guarantee needs
a verifier with explicit semantics and scope. Learned policies cannot grant
their own authority.

## 4. Internal development retained from AEOD

| Mechanism | Contract or candidate mathematics | Acceptance condition |
| --- | --- | --- |
| Typed concepts/rewrites | Attribute, relation and dependency changes; assimilation within a model, accommodation of its structure | Provenance, consistency and protected competence survive |
| Abstraction | Common action/outcome projections; causal abstraction additionally maps interventions | Transfer beyond renaming beats competent raw/cached controls |
| Adaptive instrumentation | Authorized changes to observation configuration | Better evidence/decisions after collection and maintenance cost |
| Procedures/compilation | Trusted compositions with applicability, termination, authority and recovery contracts | Qualified outcomes; savings exceed training, verification and maintenance |
| Concurrent activities | Shared competence, isolated binding state; \(\sum_jB_{ij}c_{ij}\le C_i\) | Correct dependencies, versioned joins and bounded work |
| Transfer/interference | \(T_{ij}=E[\mathcal L_j(\theta)-\mathcal L_j(\theta-\eta g_i)]\) | Directional held-out effects; gradient alignment alone is insufficient |
| Fission/delegation/merging | \(V(d)=J_H^{\rm net}(S^d)-J_H^{\rm net}(S^0)\) | Matched continuation with all transition costs counted once |
| Mentorship | Artifact transfer, practice, independent qualification and conditional fallback | Child competence distinct from access to its parent/external model |
| Communication | Outcomes with/without delivery under matched conditions | Recipient benefit after cost; receipt alone is not learning |
| Retention/negative memory | Contextual reuse/avoidance benefit minus retention/retrieval costs | Versioned applicability, revisitation and dependency-aware recovery |

Interesting concepts or long queues do not automatically justify permanent
cells. Compare scheduling, caching, smaller skills and delegation first.
Changes can harm competence or observability as well as reduce overhead.

Optional machinery remains optional: information bottlenecks, hysteretic
split/merge thresholds, burst-sensitive arrival models and mode-dependent
Lyapunov analyses. Compare each against simpler alternatives. Hawkes stability
conditions concern specified kernels; dwell-time inequalities need concrete
dynamics, reset bounds and an actual Lyapunov function. No general BrainOS
stability certificate follows from the notation.

## 5. Mixed evidence, incentives and implementation ownership

Combine real state inspection, tool contracts, configurations and logs with
versioned online evidence and controlled execution/replay. Documentation
suggests meanings and explanations; local observations test applicability;
interventions test effects. Missing logs may mean missing coverage. Join by
event time/configuration, not merely retrieval time. External text is data,
never execution authority.

Expansion, challenge, connection, application and consolidation are activities,
not permanent personalities. Internal disagreement is neither corroboration
nor a reward. Evaluate later checked usefulness, consequential error correction
and full workflow cost. Proper scoring rules require well-specified resolved
outcomes. Common models/copied sources create correlated error. Consensus
or a game-theoretic equilibrium does not establish truth.

Philosophy supplies discovery/justification and descriptive/normative
distinctions. Psychology offers hypotheses about abstraction, questioning
and proceduralization, not mandatory machine stages. Game theory highlights
incentives, coordination and external strategic actors. AI supplies candidate
algorithms. These contributions have different evidential status.

Extend PrimitiveExecutor, ResearchService, KnowledgeBase, acquisition,
concepts, Activities/Scheduler, Exchange/Directory/Reliability, skills,
memory and DevelopmentLoop under doc 109's owners. AcquisitionLearner selects
supplied options; it does not currently invent semantic questions. Forest's
four-input predictor cannot become a document reasoning engine by adding
retrieval. Governed semantic models may supply that capability; record their
borrowed knowledge/version/cost and evaluate retained performance with their
help restricted. No second global controller, ledger or knowledge store is
implied by the mathematical decomposition.

The trusted accounting invariant is available + held + spent = issued minus
exported resources within the declared scope. Failed attempts remain paid
after rollback. Model confidence cannot override that invariant or authority.

## 6. Evaluation and the next integrated experiment

The cumulative-learning hypothesis is

\[
C_\epsilon(\mathcal T_{\rm new}\mid K_{\rm prior})
<C_\epsilon(\mathcal T_{\rm new}\mid\varnothing).
\]

Predeclare competence threshold, confidence requirement, task distribution
and cost conversion. Include retention/retrieval and applicability checks.
Report conditional new-task cost separately from lifetime cost including
prior acquisition. Amortization requires a declared horizon/demand model.

| Hypothesis | Required discriminating assessment |
| --- | --- |
| Inquiry helps | Encounter-generated questions improve later actions beyond supplied-question controls |
| Abstraction helps | Transfer across mechanisms/representations beats raw learning and caching at matched access/cost |
| Challenge helps | Independent checks reduce consequential errors beyond equal-budget ordinary research |
| Capability learning helps | Qualified procedures improve economics over repeated deliberation |
| Retention helps | Lower acquisition cost after retention and retrieval overhead |
| Organization helps | Developmental allocation beats competent fixed/shared alternatives over a workload horizon |

Continue one integrated loop: encounter an unfamiliar capability without an
anomaly; propose a question; inspect local and external evidence; distinguish
alternative explanations; choose an authorized probe with a qualified
continuation; preserve required behavior; retain an artifact; test genuinely
new cases. Include inability to certify a safe continuation and inconsistent
model sets, not just successful intervention.

Use raw, supplied-workflow, caching, no-retention and matched-cost challenge
controls. Hold semantic-model access constant. Include noise, stale evidence,
copied sources, policy changes, unidentifiable effects and communication costs.
Predeclare hidden cases and cost definitions. Cybersecurity domain coverage
is an external descriptive reference; node count or taxonomy resemblance earns
no utility credit.

## 7. Evidence and document ownership

- [117](117-live-cyber-breadth-assessment.md) preserves a historical live snapshot.
- [120](120-aeod-standalone-engineering-check.md): eight selected engineering
  checks; concept competence ties the equal-cost raw control.
- [121 transfer](121-integrated-epistemic-transfer.md): real SQL with captured
  documentation; 85 versus 43 declared units, with simple caching also at 43.
  Question templates/actions are supplied.
- [121 migration](121-migration-phase-execution.md) is a separate software
  migration report, not the epistemic-transfer pilot.

These reports retain their scope/outcomes and were not rerun for this
documentation consolidation. No new causal discovery, robust-control proof,
runtime implementation, live migration or architecture acceptance is claimed.
The [archive](../archive/2026-12-02-epistemic-math-consolidation/README.md)
preserves exact older drafts; paths 118, 119 and discoverymath point here.

Subsequent engineering evidence: [132](132-finite-inquiry.md) implements
finite pure-observation valuation and [133](133-finite-trajectory-admission.md)
implements finite common-policy trajectory admission. These test selected
conditional calculations; neither establishes live autonomous inquiry,
model adequacy, infinite-horizon control or the full developmental synthesis.

## 8. Research anchors and limits

Focused synthesis, not an exhaustive systematic review or proof. Abstracts
and selected accessible passages were checked; book-length sources were not
audited in full in this session.

| Anchor | Contribution and limit |
| --- | --- |
| [Kaelbling, Littman, Cassandra](https://www.cassandra.org/arc/papers/aij98.pdf) | POMDP belief-space control under specified models |
| [Peters, Janzing, Schölkopf](https://web.math.ku.dk/~peters/jonas_files/ElementsOfCausalInference.pdf) | SCMs, interventions and identification assumptions |
| [Feldbaum](https://www.mathnet.ru/php/archive.phtml?jrnid=at&option_lang=eng&paperid=11622&wshow=paper) | Coupled control/learning, not endogenous computational organization |
| [Rubenstein et al.](https://arxiv.org/abs/1707.00819) | Cross-level causal consistency needs intervention mappings |
| [Sutton, Precup, Singh](https://www.sciencedirect.com/science/article/pii/S0004370299000521) | Temporally extended options with initiation/policy/termination |
| [Alur et al.](https://www.cis.upenn.edu/~alur/SyGuS13.pdf) | Grammatical synthesis and verification contracts |
| [Hay et al.](https://arxiv.org/abs/1207.5879) | Value of computation in explicit decision settings |
| [Forestier et al.](https://www.jmlr.org/papers/v23/21-0808.html) | Self-generated goals in bounded experiments |
| [Active KG completion](https://www.sciencedirect.com/science/article/pii/S0020025522004479), [ignorance-base](https://pmc.ncbi.nlm.nih.gov/articles/pmid/37270143/) | Missing relations/entities and recognized unknowns within specified machinery |
| [Kedrick et al.](https://onlinelibrary.wiley.com/doi/full/10.1111/cogs.13253) | Human question/foraging/retention associations, not agent efficacy |
| [Dewey](https://www.gutenberg.org/files/37423/37423-h/37423-h.htm), [Piaget excerpt](https://www.marxists.org/reference/subject/philosophy/works/fr/piaget2.htm) | Historical inquiry/schema frameworks, not computational guarantees |
| [Anderson](https://gwern.net/doc/iq/1982-anderson-2.pdf), [Tenenbaum et al.](https://web.stanford.edu/~ngoodman/papers/tkgg-science11-reprint.pdf) | Proceduralization and structured abstraction hypotheses |
| [Friston et al.](https://www.fil.ion.ucl.ac.uk/~karl/Active%20inference%20and%20epistemic%20value.pdf) | Epistemic/pragmatic formulation under specified generative models |
| [Proper scores](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf), [peer prediction](https://pubsonline.informs.org/doi/abs/10.1287/mnsc.1050.0379), [Hong/Page](https://doi.org/10.1073/pnas.0403723101) | Reporting incentives and functional diversity under assumptions; agreement is not truth |

Additional textbook reading targets: Ljung on identification; Milanese et al.
on bounded-error estimation; Aubin on viability; Borrelli/Bemporad/Morari on
constrained predictive control; Grünwald on MDL; Lindley and
Chaloner/Verdinelli on experimental design. Adaptive control, stochastic
network optimization, multi-task/continual learning and hybrid systems remain
implementation-specific lanes. Naming them does not certify a workload model,
uncertainty bound, estimator or stability result.
