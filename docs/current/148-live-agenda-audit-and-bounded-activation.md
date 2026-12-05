# Running-system audit: agenda expansion and bounded activation

Status: **audit supported; full developmental integration unresolved**,
2026-12-05 UTC. Extends [147](147-purpose-directed-development-integration.md),
not a new architecture or domain curriculum.

## Captured evidence

Read-only captures of the existing process: cycles **40410, 40411, 40412**,
`results/demo-overhaul/development-audit-20261205/manifest.json`. Each response
has a timestamp and SHA-256. Endpoints were sampled sequentially. The process
does not attest its loaded source revision. Current-source fixes below were
tested in isolated stores, not silently loaded into that process.

Reproduce with `py tools/audit_live_development.py --output <new-directory>`.
The tool only reads snapshot/framework/diagnostics endpoints, uses no proxies
or redirects, bounds response size/sample count, and never invokes controls,
goal probes, providers or the live Store directly.

| Observation | Meaning and limitation |
| --- | --- |
| Founder configuration records one cell; captured population is five, versus six in the earlier inspection | Population is not fixed at six. This is recorded configuration, not an independent replay of genesis. Current cell-count growth is not evidence of semantic specialization. |
| Fixture schedule remains the supplied named scenarios | The training task universe remains supplied. Removing names alone would not generate an open research agenda. |
| 9,960 completed research operations in the first captured frame; all 32 recent request keys begin `validation:` | Activity volume reflects existing-model measurements, not discovery of thousands of independently verified subjects. |
| Synthetic discovery has 56,406 steps: 14,102 taught tasks and 42,304 inquiries | These counts concern a separate primitive-estate learner, not the neural Forest's acquisition of semantic competence. |
| All 100 recent source queries target `r5`; active concepts have five induced and four taught provenance records | Concentration can be rational exploitation; forcing equal source use would manufacture diversity. Scope/value space remains bounded by the synthetic estate. |
| Current training audit is balanced, no held FLOPs, no engine fault | Governance appeared balanced at the observed boundaries. It does not prove every failure path is correct. Fault injection below found a counterexample. |
| Current source reachability is 51/75 core modules; semantic, local provider, instruments, purposes and competence adapter are outside the Observatory path | Implementations and an installed provider are not the same as integrated execution. Reachability is a lower bound, not proof of actual loading. |

Local Ollama advertises the intended model and digest, but no inference was
invoked in this audit. Provider availability does not establish live model use.

## The bounded universe in source

1. `observatory_server.Engine` supplies Forest training blocks through
   `seasons.train_block`. The live fixture selects those blocks from its
   schedule; models initially accept four numeric features.
2. `observatory/framework.py:request` admits only a regime in that schedule.
   `_investigate` evaluates existing nets and returns their measured errors.
   `_analyze` selects the smallest error. No semantic source acquisition or
   research-question generation occurs there.
3. `observatory/discovery.py` opens a separate synthetic Estate/agent.
   `discovery/environment.py` supplies a fixed source catalogue and four code
   values. `DevelopmentalAgent.inquire` selects among supplied observations and
   actuators. That policy can learn which source is useful without discovering
   a new subject, relation type, capability or source beyond its interface.
4. `observatory/development.py` passes supplied context owners to
   ForestDevelopment. DevelopmentLoop measures interference and other pressures
   on those responsibilities. It cannot create semantic responsibility evidence
   absent from the research/learning path.

The root gap is the disconnected chain from **purpose and observed entities to
new questions, acquired evidence, independently useful learning and recurring
responsibility**. A new-cell threshold cannot repair that missing input.
Deleting the database would restart these same bounded mechanisms.

## Bounded activation: what a new lane must earn

These are distinguishable decisions through existing owners, not required
stages, fixed cell roles, a taxonomy or a new controller:

| Decision | Necessary evidence | Existing owner / boundary |
| --- | --- | --- |
| Investigate a candidate question | Purpose-linked observation, missing relation, contradiction, applicability uncertainty or useful unknown; a bounded authorized attempt | Compatible proposals, SemanticProposer as untrusted proposer, ResearchService and kernel admission |
| Retain or consolidate a distinction | Evidence that it supports a useful prediction/action or reduces repeated acquisition cost, with provenance and applicability | KnowledgeBase and ConceptRefiner; a language description alone does not qualify it |
| Acquire competence in the current cell | Learning experience and independent evaluation against an appropriate baseline | Forest for neural learning; SkillRegistry for independently executable procedures; never conflate the two |
| Treat work as a continuing responsibility | Observed recurrence, dependence of useful outcomes on the work, maintenance demand and qualified applicability | Activities, outcome records, Directory and developmental memory |
| Activate or delegate additional capacity | A governed comparison against keeping the generalist, retraining, consolidation, capacity changes and consultation; net benefit after transition, verification, communication and maintenance | Existing DevelopmentLoop/Organization trials and authoritative publication |
| Retain, revise or deactivate the responsibility | Subsequent usefulness, costs, staleness and changed demand; preserve negative evidence and useful inactive competence | Existing lifecycle, retention and invalidation owners |

Semantic distance or an unfamiliar word is insufficient to justify a new cell.
The defensible boundary is **a consequential, recurring distinction whose best
supported handling differs enough that a different allocation improves net
purpose outcomes**. Such evidence can also justify a procedure, a knowledge
resource or better routing inside the existing cell.

Unknown developmental value permits a bounded exploratory trial, not automatic
permanent activation. Where defensible uncertainty bounds exist, require a
conservative improvement over the best comparable non-structural alternative.
Otherwise record unknown/inconclusive and acquire more evidence. Do not invent
confidence bounds. Stable demand and switching costs should discourage thrashing;
do not impose a permanent hierarchy. Descendants use the same rules without
receiving greater trusted authority.

## Research informing the implementation

- [IMGEP, Forestier et al.](https://www.jmlr.org/papers/v23/21-0808.html):
  generated goals, progress-directed selection and reuse of exploration data
  support adaptive agenda formation. Its experiments do not qualify BrainOS
  semantic discovery or security specialization.
- [Learned goal spaces](https://www.frontiersin.org/journals/neurorobotics/articles/10.3389/fnbot.2020.555271/full):
  goal representations themselves can be learned rather than enumerated. A
  learned space still needs grounded outcomes and limits; embedding novelty
  does not establish purpose value.
- [Self-generated questions](https://doi.org/10.1111/cogs.13253): distinguishing
  the recognition of a gap from its formulation as a question is useful here.
  Human learning evidence is not a guarantee about an engineered agent.
- [Voyager](https://arxiv.org/abs/2305.16291): state-conditioned curriculum,
  feedback and retained executable skills are an informative integration
  example. It does not demonstrate independent neural acquisition through
  gradient updates; do not import its controller as another BrainOS owner.
- [Rational metareasoning](https://doi.org/10.1016/0004-3702(91)90015-C):
  research and deliberation must pay for their effect on later decisions.
  Bounded exploration remains necessary when downstream value is unknown.

## Concrete fault found and repaired

Fault injection reproduced three serial Forest defects: promotion refusal
escaped after mutating the live model; a post-computation exception rolled
back its charge; training ran inside an encompassing transaction before
admission was durable. ADR 0026 makes serial candidates private, commits
admission before work, preserves attempted spend, and restricts live publication
to the authorized owner boundary. Caller transactions that hide admission are
refused before execution.

Six targeted tests now pass, including actual child-process death after compute,
idempotent Runtime reconciliation, rejected promotion, failed publication and
unchanged live models. A 120-cycle comparison substitutes the two serial methods
from pinned `768a84f` into the otherwise identical current engine: model states,
edges, burn, reserves and charges match exactly. Evidence:
`results/demo-overhaul/serial-training-parity.json`. This is correctness parity,
not a speedup claim. Focused neural/recovery/architecture tests: 65 passed;
full regression is pending for this change.

This repair is a necessary safety condition for bounded learning/activation.
It does **not** close the agenda, semantic-to-neural or endogenous organization
gaps. ADR 0021 S2/S3 remain required; the existing running fixture process was
not restarted or reset. Resume the integration from the source-derived gates in
147 rather than treating population growth as the next acceptance target.
