# Integrated developmental inquiry: research design

Mathematical follow-up: [120 AEOD standalone engineering check](120-aeod-standalone-engineering-check.md)
executes a bounded subset of `docs/discoverymath.md` and records its controls,
results and untested conditions.

Status: proposed research program, 2026-12-02. This redesign broadens
[118](118-research-drivers-and-discovery-start.md) from inquiry selection
to a complete account of understanding, evaluation, action and organization.
It incorporates the user's requirement to combine actual data, collected
logs, online research and measured workflows across multiple nodes.
It does not claim that the integrated loop is implemented or validated.

## Central question and recommendation

How can a resource-bounded organism encounter an unfamiliar environment,
develop revisable concepts and explanations, discover opportunities for
inquiry, acquire warranted beliefs and useful procedures, and reorganize
work when demonstrated benefits justify the change?

Use an integrated inquiry loop rather than making curiosity, debate or
prediction error the universal controller. Philosophy supplies distinctions
between discovery, justification and normative evaluation. Psychology
suggests mechanisms for question formation, abstraction and skill learning.
Game theory exposes incentives, strategic interaction and coordination costs.
AI supplies candidate algorithms and executable representations. These
contributions have different evidential status; their combination is a
BrainOS research hypothesis, not an established unified theory.

The nine cybersecurity domains remain an external coverage reference.
Neither these disciplines nor their subdomains become a prescribed node map.

## Four research lenses

| Lens | Questions for the research | Candidate operational interpretation | Limit |
| --- | --- | --- | --- |
| Philosophy of knowledge and inquiry | What was observed, inferred, assumed or justified? What would change a claim? | Evidence-linked claims, competing explanations, explicit scope and revision conditions | Plausible explanations and useful beliefs can still be false |
| Philosophy of action and normativity | Which ends and constraints are legitimate? How do requirements conflict? | Authorized purposes, versioned policy artifacts, explicit trade-offs and hard boundaries | Description of existing practice cannot alone justify what ought to be permitted |
| Developmental/cognitive psychology | How are questions, concepts, relations and skills acquired and revised? | Question generation, relational abstraction, model revision, practice and qualified procedure compilation | Human developmental theories do not establish machine stages or implementation efficacy |
| Game theory and collective cognition | What encourages reliable reporting, complementary work and useful challenge? | Shared outcomes, independent evidence collection, calibrated forecasts, coordination and contribution accounting | Agreement or equilibrium need not mean truth or good security |
| AI and decision/control theory | How can these operations run under partial observation and limited computation? | Active acquisition, structured models, semantic tools, bounded metareasoning and staged concurrent activities | An available algorithm does not establish that its estimates or assumptions fit the live organism |

## Epistemology and relational understanding

Retain distinctions between an observation, its interpretation, a general
claim, a local applicability judgment, a proposed explanation and a
demonstrated procedure. Logs are observations produced by instrumentation;
they can be incomplete, delayed, misleading or compromised. Absence of a
log event is not proof that an event did not occur.

Concepts may be supported by shared attributes, relational roles or effects
of action. Neither a word match nor a high-frequency cluster is sufficient
evidence that a useful concept formed. Entities can also have properties
that matter before all relations are understood; avoid making relational
semantics an absolute claim that isolated observations have no meaning.

Maintain candidate latent explanations, not invented ground truth. Distinct
hidden states can produce the same observations. Seek distinguishing
evidence where feasible and preserve ambiguity where it is not identifiable.
Correlation in logs does not by itself establish causation.

Dewey's reflective inquiry emphasizes examining the grounds and consequences
of beliefs [S1]. Abduction helps propose explanations, but explanation
generation and justification require separate scrutiny [S2]. For BrainOS,
this means a question or hypothesis may be generated speculatively while
retained claims require an explicit evidence and applicability trail.

## Psychology: development without a fixed stage ladder

Assimilation, accommodation and equilibration offer a historical vocabulary
for interpreting within-model learning, representation change and response
to conflict [S3]. They are useful analogies, not permission to encode a
Piaget-like sequence of compulsory machine development stages.

Probabilistic models over structured representations illustrate how
abstraction and learning can interact [S4]. Self-generated questions are
associated with information seeking and retention in the human study
reviewed in doc 118 [S5]. IMGEP supplies an algorithmic example of autonomous
learning-goal generation and reuse [S6]. None independently establishes
open-world technical understanding from arbitrary documents.

Anderson's skill-acquisition theory distinguishes interpreted domain
knowledge from proceduralized performance [S7]. The engineering hypothesis
is that a repeated, successful deliberative workflow can sometimes be
replaced by a cheaper qualified procedure or model. Demonstrate accuracy,
applicability and failure detection after compilation; repeated execution
alone does not certify a skill.

## Teleology, viability and requirements

Record whose authorized purpose is being served and which variables matter:
availability, integrity, confidentiality, business dependencies, recovery,
human costs and resource ceilings. Criticality can be investigated from
dependencies and impact evidence, but its normative importance requires
operator/stakeholder requirements. The organism cannot infer all legitimate
policy from what happens to be configured today.

Treat policies and standards as versioned evidence and requirements with
issuer, jurisdiction/scope, applicability, exceptions and conflict state.
Learning that a framework recommends a control is different from establishing
that it is mandatory or suitable in this estate. Institutional requirements
must be supplied or acquired from legitimate sources; they need not emerge
spontaneously from telemetry.

Keep epistemic progress and pragmatic outcomes separately observable.
Active inference formalizes epistemic and pragmatic considerations within
particular generative models [S8]; it does not remove the need to specify
preferences, model assumptions or legitimate authority. Preserve trade-off
vectors or partial orderings where utilities are not comparable. An
intervention that reduces exposure but disrupts service must report both.

## Game theory: productive competition and cooperation

Distinguish three situations: internal nodes cooperating on one authorized
purpose; external actors with potentially different objectives; and source
providers whose reporting incentives may differ. Do not assume every node
is a self-interested strategic player, or assume external actors cooperate.

For internal investigations, create temporary activities for proposing,
testing, challenging and integrating claims. Avoid rewarding disagreement,
agreement, eloquence or investigation volume. Evaluate resolved predictions,
independently supported error corrections and downstream outcomes, including
the cost of duplicated work. A challenger can conclude that the original
claim survives. A valid challenge must name an alternative, missing condition
or potential falsifier and a feasible evidence route.

Proper scoring rules offer tools for assessing probabilistic forecasts when
outcomes are well-defined and later observed [S9]. They do not establish
truth for unresolved prose or eliminate incentives to select easy cases.
Peer prediction studies reporting incentives under explicit assumptions
[S10]; it is not a general justification for treating consensus as evidence.
Shared models, copied documents and common upstream sources create correlated
errors even when nodes are physically separate.

Hong and Page show advantages of functional diversity under specified
problem-solving conditions [S11]. This motivates testing complementary
methods and information sources, not assuming that adding more agents
improves results. Compare independent collection, staged collaboration and
single-worker baselines at equal total cost. Measure coordination overhead
and evidence duplication. External-adversary models must also be tested
against changing behavior rather than assuming a stationary opponent.

## Mixed evidence loop and workflow discovery

The central process combines four complementary evidence channels:

| Channel | Contribution | Required distinction |
| --- | --- | --- |
| Actual state inspection | Inventory, configurations, identities, versions and dependency observations | What is observable now versus what is inferred or inaccessible |
| Logs and event histories | Sequences, timing, recurring behavior and action outcomes | Event time versus collection time; missing coverage versus observed absence |
| Online research | Protocol semantics, vendor behavior, advisories, studies, standards and policy context | Published general claim versus its applicability to this local environment |
| Controlled execution or replay | Compare explanations, checks and candidate workflows | Association versus tested effect; replay/sandbox result versus production result |

An encounter can launch inquiry without any detected defect. For example,
a tool receipt may reveal an address-bearing interface. The organism can
investigate meanings, relationships and possible actions. Its ability to
use a tool suggests hypotheses about other principals, but does not establish
their privileges, installation state, reachability or authority.

Questions generated from logs can guide online research. Documentation can
suggest a missing local observation. That observation can contradict the
documentation's applicability or reveal a new entity. A failed procedure can
reopen a claim or expose an inadequate concept. These flows are recursive;
they are not a single pass through a six-step pipeline.

Each investigation should carry: encounter/evidence references; its question
or exploratory target; current alternatives and known unknowns; selected
operations; cost and authority limits; dependencies; expected observations;
stopping/revisit conditions; and outcome/retention criteria. Exploratory
work may declare value unknown and use a bounded allowance rather than a
fabricated value-of-information estimate.

Workflows are versioned compositions of trusted operations, not generated
code executed directly from a document. Nodes may propose alternatives such
as inspecting configuration before searching documentation, researching an
unfamiliar field before interpreting a log, or parallel collection followed
by a join. Choose the order according to dependencies and observed return.
Concurrent work must use compatible observation windows and explicit joins;
merging stale configuration with newer logs can create a false explanation.

Candidate workflow comparison must declare the task/context, information
access, semantic-model access, baseline and total budget. Measure factual
accuracy, evidence coverage, latency, retries, compute, external requests,
operator burden and operational side effects. Cache and consolidate repeated
reads without counting copied evidence as independent corroboration.
The best workflow is conditional on the environment and constraints; no
universal workflow is asserted in advance.

## Representations and existing BrainOS owners

World statements, ignorance records, requirements and competence claims are
logically distinct views, not a mandate for four databases. Preserve raw
evidence and typed references with producer, time, digest, dependencies,
scope, uncertainty and revision status. Semantic models may propose
questions and extractions; their statements remain fallible candidates.

| Existing owner | Proposed extension to investigate |
| --- | --- |
| PrimitiveExecutor and capability setup | Authorized readers, log collectors, search/retrieval and bounded execution contracts |
| AcquisitionLearner | Learn source/operation return from measured results; new semantic options need a separate, explicit proposal adapter |
| KnowledgeBase, concepts and retained artifacts | Evidence-backed claims, relational distinctions and linked unknowns with revision lineage |
| ResearchService | Execute encounter-generated inquiries as well as supplied questions and internal validation |
| Activities and Scheduler | Dependency-aware investigations and concurrent workflow branches with owned staged results |
| Exchange, Directory and Reliability | Evidence lineage, competence-based consultation, source dependence and outcome calibration |
| Skills and DevelopmentLoop | Qualify reusable workflows and consider delegation/fission only after measurable demand and benefit |

Keep the doc 109 ownership and resource contracts. The four-input Forest
predictor is not the semantic processor for arbitrary prose. A governed
external model is a possible capability; account for its pretrained knowledge,
model version and cost. Measure retained competence with that capability
restricted or absent to distinguish acquisition from repeated borrowing.
Do not create another research controller, global scheduler or budget ledger.

## Experimental program and acceptance

Start with an authorized replay corpus joining real state observations,
timestamped logs, versioned public documents and independently assessed later
cases. Use real data with appropriate access scope and record where it is
incomplete. Expose capabilities without supplying domain assignments, desired
question sequences or the cybersecurity mind map as a training objective.

Compare matched-cost arms: supplied-problem-only inquiry; bounded random
encounter exploration; semantic encounter-generated inquiry; that inquiry
with selective challenge; and alternative workflow/coordination policies.
Keep information and semantic-model access comparable. Introduce an unfamiliar
tool, an unseen relation, a stale source, a policy conflict, noisy logs,
correlated sources, delayed events and a misleading initial interpretation.

Assess separately: discovery of useful questions beyond supplied tasks;
correct entities/relations and justified uncertainty; correction of false
claims; local applicability; requirement coverage and trade-offs; retained
procedure performance; transfer to new systems; and full lifetime costs.
Include failures to abstain, unproductive novelty chasing, endless challenge,
premature compilation and coordination overhead. Predeclare independent
assessment and seed/corpus splits before the experimental run.

The first acceptance slice should show that an observation generates an
unsupplied but answerable question, online/local evidence changes its answer,
a checked workflow improves a later task, and its retained artifact remains
useful under changed conditions. Only then test whether recurring demand and
interference justify functional division at matched cost. Cell count and
resemblance to nine domains earn no utility credit.

## Sources, reading scope and status of claims

This is a focused cross-disciplinary synthesis using primary works,
publisher abstracts and selected accessible passages, not an exhaustive
systematic review or a line-by-line implementation audit. Historical theory,
human empirical results, formal results under assumptions, algorithmic
demonstrations and BrainOS proposals must not be treated as equivalent proof.

- **S1** Dewey, *How We Think* (1910), primary text:
  https://www.gutenberg.org/files/37423/37423-h/37423-h.htm
- **S2** *Scientific Discovery*, Stanford Encyclopedia of Philosophy,
  scholarly orientation on abduction and justification (secondary source):
  https://plato.stanford.edu/entries/scientific-discovery/
- **S3** Piaget, *The Construction of Reality in the Child*, translated excerpt,
  historical assimilation/accommodation framework:
  https://www.marxists.org/reference/subject/philosophy/works/fr/piaget2.htm
- **S4** Tenenbaum et al., *How to Grow a Mind* (2011), authors' reprint:
  https://web.stanford.edu/~ngoodman/papers/tkgg-science11-reprint.pdf
- **S5** Kedrick et al., self-generated question asking (2023):
  https://onlinelibrary.wiley.com/doi/full/10.1111/cogs.13253
- **S6** Forestier et al., IMGEP (2022):
  https://www.jmlr.org/papers/v23/21-0808.html
- **S7** Anderson, *Acquisition of Cognitive Skill* (1982), primary-paper scan:
  https://gwern.net/doc/iq/1982-anderson-2.pdf
- **S8** Friston et al., *Active inference and epistemic value* (2015), author PDF:
  https://www.fil.ion.ucl.ac.uk/~karl/Active%20inference%20and%20epistemic%20value.pdf
- **S9** Gneiting and Raftery, proper scoring rules (2007), author PDF:
  https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf
- **S10** Miller, Resnick and Zeckhauser, peer prediction (2005), author PDF:
  https://rzeckhauser.scholars.harvard.edu/sites/g/files/omnuum4441/files/rzeckhauser/files/feedback.pdf
- **S11** Hong and Page, functional diversity (2004), primary paper:
  https://doi.org/10.1073/pnas.0403723101

Doc 118 supplies the complementary knowledge-completion, ignorance-modeling,
curiosity, foraging and metareasoning references. Doc 117 preserves the live
system observation; this redesign does not imply that its simulated tasks
have become real investigations. No runtime or live database was changed.
