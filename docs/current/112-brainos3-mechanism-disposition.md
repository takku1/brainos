# 112 BrainOS 3 mechanism disposition

Status: recommendations at `9921573`, 2026-12-02. These classifications
guide proposed migration; they do not delete or deprecate additional
code. They preserve conditional successes and honest negatives from
[108](108-brainos3-research-traceability.md).

| Mechanism | Disposition | Reason and adoption/removal condition |
| --- | --- | --- |
| Store, Authority, Budgets | Retain and repair bounded defects | Strong engineering foundation. A03 needs a focused repair; common recovery needs evidence. No replacement backend justified. |
| `governed` and `governed_job` | Retain; reconcile their documented contracts | Immediate operations and durable staged attempts have different recovery semantics. A journal idempotency label is not a durable receipt. Do not merge by renaming. |
| Runtime, Scheduler and Activities | Retain one composition root and worker registry | Existing intentional activity/binding/job ontology already exists. Integrate real competence through adapters instead of creating another executor. |
| Forest and TinyNet | Retain current live neural owner and scientific baseline | Synchronous Forest learning is not automatically migrated by companion Cell ticks. Require version/persistence parity before changing ownership. |
| Organization and DevelopmentLoop | Consolidate interfaces with live development, preserve workspace isolation | ADR 0008 deliberately chose mirrors. Do not turn the trial registry into another live population. Pressure priority remains a baseline until economics improves it. |
| ResponsibilityRouter | Retain typed responsibility owner | Has live behavior and verification controls; changing its policy needs causal tests. It must reconcile with population transitions. |
| PrimitiveExecutor and SkillExecutor | Retain trusted executable boundaries | Named contracts/data inputs are useful; metadata/prose alone is not a skill. Share receipts and proposal metadata without a second registry. |
| AcquisitionLearner and ConceptRefiner | Retain separate learners; connect through evidence/version contracts | R27 partial concept recovery and acquisition trap. Concept-induced acting has not beaten raw acting; preserve raw fallback and supplied-task provenance. |
| ResearchService and KnowledgeBase | Retain policy/substrate distinction | Coalescing and retention have conditional benefit. Research slots are throughput, not autonomous cells. Keep verification/VOI configuration explicit. |
| Directory and Exchange | Retain transport versus selection distinction | Learned whom-to-ask has synthetic evidence; live autonomous consultation is open. Add exact policy restoration before live adoption. |
| Medium, Exchange and EdgeAdapter | Retain as distinct typed channels | Local projections, durable transport and learned neural consultation have different guarantees. Common envelopes may connect them; wholesale replacement is unsupported. |
| `valuation.candidate`, Proposal and Regulator | Consolidate around existing contracts | Unknown is already represented. Fix A04; add horizons/unit/applicability identity rather than creating a universal estimator with invented numbers. |
| Goal-0 sequential diagnosis | Isolate as an optional intentional-policy candidate | Formation-only finding, no proved developmental improvement. Do not promote as organism master controller. |
| Old retrospective Goal-0 and frozen experiment runners | Retain isolated/deprecated status | Doc 49 withdrew compliant claims. They remain historical controls, not deletion candidates. |
| DevelopmentalMemory and archives | Retain typed owners; consolidate references and credit | Compatibility and provenance checks are real; lifetime savings and retention economics remain unproved. Do not erase failures or duplicate counterfactual credit. |
| Inheritance and mentorship | Retain optional operations | Copying can save cost; frozen copies can cap out and teaching can lose. Use relative continuing checks and all-cost baselines. |
| Reliability and provenance | Retain independent verification boundary | Verified-outcome pooling has conditional evidence; copying is not corroboration and independence discounting is not always materially helpful. |
| Sequential acceptance | Retain off by default | R23 did not support adoption. New evidence, not pressure to consolidate, must change the default. |
| Short-horizon low-value retirement | Isolate policy choice pending longer-horizon evidence | Development-2 over-pruned. Implemented retirement operation is not proof that its trigger is economically sound. |
| Latent rotation, ridge, hub and compression | Retain standalone optional codecs | Preserve reproducible math and SVD improvement. K2/K4 and full provenance must precede live eligibility. No shared latent-space mandate. |
| Spiral | Isolate optional research track | Composition/baseline learnability still open; no runtime dependency or usefulness basis for default adoption. |
| Legacy demo development controllers | Retain explicit comparison arm | They preserve prior behavior and frozen tests. A new default does not authorize their deletion. |
| Demo framework, bridge and persistence adapters | Consolidate only demonstrated reusable contracts | Keep world/evaluator logic in demo. Remove duplicated orchestration only after ownership, recovery and compatibility replacement are demonstrated. |
| Obsolete documentation counts/coverage claims | Replace stale descriptions in living docs | Already-correct historical test counts remain historical. Current coverage must name the executed/configured path. |

## What may actually be removed

No implementation module is approved for removal by this study. Future
candidates are redundant adapter glue, duplicated handwritten governance
sequences and stale derived caches whose owning contracts are already
served by one validated provider. Prove callers, dynamic registries,
checkpoint readers, CLI/configuration, fixtures and documentation no
longer depend on a candidate before removal. Retain an old path when
it is the only faithful control or import format.

Do not remove mechanisms merely because they had a negative experiment.
A failed mechanism may be a valuable ablation or work under conditions
not yet measured. Conversely, do not force a conditional mechanism into
the default architecture merely because it has unit tests.
