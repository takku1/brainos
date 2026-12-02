# Research drivers and where discovery should start

The broader research design is now
[119 Integrated developmental inquiry](119-integrated-developmental-inquiry-research.md),
covering philosophy, psychology, game theory, AI, real observations/logs,
online evidence and measured workflows across nodes. This document remains
the narrower inquiry-driver comparison supporting that design.

Status: research synthesis and recommended experiment, 2026-12-02.
No runtime implementation or comparative efficacy claim. Extends docs 99,
109, 115 and 117. The complete developmental loop remains a hypothesis.

## Recommendation

Use self-generated learning goals as the organizing research concept,
ground candidate questions in observed entities and available actions,
and select bounded investigations through the existing purpose/resource
contracts. Use learning progress and evidence disagreement as fallible
signals, not universal rewards. No published method reviewed here is
established as the best implementation for BrainOS.

The loop is: encounter -> describe -> propose questions and explanations ->
choose a bounded inquiry -> observe/read/experiment -> challenge -> retain
qualified claims and competence -> expose new inquiry opportunities.
There need not be a defect, assigned task or explicit uncertainty estimate
before an encounter enters this loop. A recognized question is itself an
acquired artifact; it is not a prerequisite for all exploration.

## Research comparison

| Foundation | What it supplies | Limitation and BrainOS use |
| --- | --- | --- |
| Intrinsically Motivated Goal Exploration Processes, Forestier et al., JMLR 2022 | Self-generation, selection and ordering of learning goals; reuse between goals | Demonstrated in bounded experimental environments, including robotics; not a general semantic research engine. Best organizing analogy for discovering what to learn. |
| Intelligent Adaptive Curiosity, Oudeyer et al., 2007 | Seek situations where learning makes progress | Progress estimates depend on representation and comparable observations. Use as a measured proposal signal, not a reason to endlessly revisit easy topics. |
| Affordance discovery, Chavez et al., 2016 | Learn relations between objects, actions and effects through interaction | Sensorimotor results do not establish document understanding. Tool descriptions and authorized receipts provide an analogous starting point. |
| Active knowledge graph completion, 2022 | Generate queries for missing relationships, including missing entities, from learned open-path rules | Needs an existing graph and rule-learning machinery; cannot bootstrap all meanings from nothing. Use after evidence-grounded relational representations exist. |
| Self-generated question asking, Kedrick et al., 2023 | Makes question formulation an explicit part of learning | Human study with 135 participants; associations do not demonstrate autonomous agent efficacy or a causal curiosity mechanism. |
| Ignorance-base, Boguslav et al., 2023 | Retain recognized missing/disputed knowledge and knowledge goals | Starts from scientific language and supporting vocabularies; represents known unknowns, not all unknown unknowns. |
| Information foraging, Pirolli and Card | Choose sources/patches by expected information return and access cost | Information scent can mislead; publication popularity is not truth. Useful for source acquisition and deciding when to switch sources. |
| Rational metareasoning, Hay et al., 2012 | Select computation by expected improvement in the eventual decision | Studied in selection problems, not arbitrary lifelong discovery. Use to distinguish spending on inquiry from actual downstream benefit. |
| Exploration via disagreement, Pathak et al., 2019 | Ensemble disagreement guides exploration in stochastic environments | Dynamics-model uncertainty is not equivalent to LLM debate or independent corroboration. Use as an alternative proposal policy to compare. |

Active inference/model-structure learning is also relevant, but this review
does not establish a particular active-inference implementation or the
user's proposed valuation equation. Avoid using the term as a substitute
for specifying measurable observations, candidate actions and outcomes.

## What should drive research?

Keep three stages distinct.

**Opportunity generation:** unfamiliar observations, newly available tools,
unexplained effects, related evidence, analogies, contradictions, unanswered
questions, stale claims and failed procedures can all propose inquiries.
These are generic opportunities, not a list of security domains. A bounded
exploratory sample can be admitted even when its future benefit is unknown.

**Selection:** compare purpose relevance, potential to enable future work,
current learning evidence, possible decision impact, source quality and
total cost. Preserve unknown/incomparable estimates as in doc 109. Do not
pretend every question has a calibrated information-gain estimate. Choose
a simple bounded reference policy before a weighted formula with arbitrary
coefficients; compare refinements experimentally.

**Retention and organizational change:** reward independently checked
usefulness, transfer and retained competence. Counts of documents, questions,
concepts, disagreements or cells are explanatory metrics, not success.
An interesting concept does not itself justify a dedicated cell. Recurring
work, interference and an economic win over continued shared execution may
justify delegation or mentored fission later.

## Where to start: encounter a tool before choosing a profession

Start with a small, authorized inventory of accessible observations and tool
contracts: what the tool accepts, what it returns, prerequisites, scope,
cost and side effects. This inventory describes capabilities; it does not
assign the concepts or questions the learner must eventually discover.
Raw observations must remain available alongside revisable interpretations.

Illustrative IP-tool path, never an encoded curriculum:

1. Encounter a local tool whose receipt contains an interface and address.
2. Record the literal fields and provenance. Ask what these fields mean and
   what observations could distinguish plausible explanations.
3. Read relevant documentation and compare it with another authorized local
   observation. Acquire distinctions only as supported by that evidence.
4. The possibility of communication suggests questions about endpoints,
   reachability, routing, identity and control. These branches may emerge
   in different orders or be deferred.
5. "I can use this, therefore others can" is a hypothesis, not a valid
   conclusion: privileges, host policy, network position and tool installation
   may differ. An investigator must distinguish these alternatives.
6. The authorized purpose can make questions about exposure and access
   restrictions worth pursuing. Documentation about a protocol does not
   establish that a particular host is reachable or vulnerable.
7. Retain source-backed statements separately from local findings, proposed
   explanations, unresolved questions and qualified procedures.
8. Repeated demonstrated work may eventually support a coherent competence
   cluster. An operator may describe it as networking or network security;
   that label must not be the cause of its creation.

Question generation can initially use a governed language model. Record
the model/version, prompt, source inputs and token/cost receipts. Its
pretrained knowledge is borrowed semantic capability. Knowledge acquired
from the current environment must have its own provenance; test retained
competence with that external capability disabled or constrained later.

## Existing owners and missing interface

PrimitiveExecutor supplies authorized operations and receipts, but currently
does not supply the complete semantic capability inventory above.
AcquisitionLearner learns returns over caller-supplied options; it does not
invent semantic questions or new operations. ConceptRefiner's experimental
distinctions are not an arbitrary document ontology. ResearchService can
schedule evidence work, but its live adapter currently measures predictions
(doc 117). These facts prohibit claiming the proposed loop is already present.

Extend existing Activities, KnowledgeBase, acquisition, concepts, skills,
reliability and DevelopmentLoop through explicit adapters. World statements,
recognized ignorance and competence qualifications are logically distinct
artifacts; that does not require three databases. Expansion, challenge,
application and consolidation are activity choices, not permanent personas.

## First discriminating experiment

Use a frozen, authorized replay of tool metadata, local observations and
versioned source documents, with hidden downstream assessment cases. Supply
only purpose and capability contracts, not networking/IAM domain assignments
or a desired question tree. Introduce an unfamiliar capability mid-run.

Compare equal-total-cost policies: supplied-problem-only research, random
encounter exploration, observation-grounded question generation, and that
same generator with progress/disagreement-directed selection. Keep semantic
model access identical; separately measure retained performance without it.
Include noise, misleading tool names, copied sources, contradictions and
cases where apparently similar users have different permissions.

Measure independently answerable questions discovered, correction of false
claims, new useful procedures, held-out task quality, transfer, retention,
retrieval/model/verification/maintenance costs and waste on noise. A good
question must be connected to an encounter and have a possible observation
or evidence route that could change the answer. An evaluator checks utility;
the question generator cannot certify its own success.

Acceptance is improved later performance at matched cost, with traceable
discovery beyond supplied questions. A plausible narrative or resemblance
to a cybersecurity mind map is insufficient. Study permanent specialization
only after this learning loop demonstrates useful competence.

## Primary sources and reading scope

Sources checked through publisher/repository abstracts and available source
excerpts in this session; this is not a full systematic literature review.

- https://www.jmlr.org/papers/v23/21-0808.html
- https://adapt.informatik.hu-berlin.de/pub/papers/ims.pdf
- https://aris.supsi.ch/entities/publication/a33cec29-28da-4aa3-8f73-962f2488a445
  (repository search abstract available; direct open failed)
- https://www.sciencedirect.com/science/article/pii/S0020025522004479
- https://onlinelibrary.wiley.com/doi/full/10.1111/cogs.13253
- https://pmc.ncbi.nlm.nih.gov/articles/pmid/37270143/
- https://www.chi1995.chistatic.hosting.acm.org/proceedings/papers/ppp_bdy.htm
- https://arxiv.org/abs/1207.5879
- https://proceedings.mlr.press/v97/pathak19a.html
- https://arxiv.org/abs/1808.04355 (prediction-based curiosity limitations)
