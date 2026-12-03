# 141 Organizational knowledge in existing owners (Gate 3 preparation)

Date: 2026-12-03. Status: **mechanisms implemented and audited for wiring,
opt-in, not wired to the live path, not qualified.** Gate 3 in STATUS. Ports the supported
results of doc 138 (H1, H2, H2b, H4) into existing owners; the original
fixtures and frozen results are unchanged.

## Owners inspected and surfaces chosen

| Owner | Role before | Surface added |
| --- | --- | --- |
| `cognition/directory.py` Directory | Individual (context, cell) competence by discounted UCB; not on the live path | Relationship and coalition evidence, feature transfer, version qualification, retirement, developmental signals, op counting, state/restore |
| `cognition/directory.py` OrganizationalRecall | (new, same module) | H4 calibrated contextual recall over a Directory |
| `cognition/devmemory.py` DevelopmentalMemory | Live (Observatory); unit, failure, success traces | `organization` trace kind, `archive_organization`, `organization_traces`, `mark_used`; credited reuse accepted for it |
| `ecology/exchange.py` Exchange | Governed transport; charges every send | Unchanged. Consultation travels as an Exchange request/response, so its communication cost is already charged |

Runtime, Activities and Scheduler (the parallel session's Gate 1 files)
are not touched. Oscillation is not a dependency.

## Mapping to the Gate 3 requirements

1. **Learned consultation.** `record_consultation(ctx, consumer,
   provider, error)` takes the consumer's verified error when it
   consulted; benefit = individual error minus consulting error.
   `choose_provider` returns a provider only when consulting is
   expected to beat working alone. Receipt, frequency and agreement are
   never inputs.
2. **Collective competence.** Individual, relationship and coalition
   evidence are separate tables. A complementary coalition (better than
   its best member by a margin) is reported as such.
3. **Organizational memory.** Directory `state()` (all three levels,
   features, versions, peaks, retirements) is snapshotted per regime as
   an `organization` trace with its reference error, under the existing
   retention value and eviction.
4. **Calibrated recall.** OrganizationalRecall uses the frozen H4
   constants (window 150, drop 0.12, revalidation 80, margin 0.08,
   40 scored outcomes, 2 candidates). A recalled snapshot is used only
   after revalidation shows it is not over-confident.
5. **Developmental feedback.** `signals()` reports demand, provider load,
   useful, internalized (the consumer now does as well alone) and
   unreliable (the help itself degraded) relationships, complementary
   coalitions and redundant cells. It decides nothing. These are inputs for
   the existing DevelopmentLoop/Organization mechanisms (mentorship,
   specialization, consolidation); no new controller.
6. **Lifecycle.** `qualify(cell, version)` down-weights evidence from an
   older competence version (stale_weight 0.25) and logs it; `retire`
   removes a cell from signals. Nothing is deleted.
7. **Resource accounting.** Directory and recall count every evidence
   entry they touch (`drain_ops()`); the caller charges that count under
   its governed operation. Consultation messages are charged by Exchange.
   Verification cost belongs to the evaluator that produces the error.

## Engineering checks

`tests/test_organizational_knowledge.py` (15 tests, synthetic outcomes):
consultation chosen only on verified benefit, coalition complementarity,
internalized versus unreliable relationships, redundancy and load,
transfer to an unmeasured context, version qualification, retirement,
op counting, JSON round trips. Recall, on an H4-shaped world (20
contexts, 8 cells, regime remaps every context):

- a recurring regime is recalled after revalidation;
- its first 500 outcomes are cheaper by more than 0.2 error than the first
  encounter of a new regime;
- a novel regime is not falsely recalled;
- a stable world raises no alarm.

Two test-world defects were found and fixed before these passed (all
contexts sharing one good cell; a learner too exploratory for regime
change to matter). The recall constants were not tuned.

These are mechanism checks only. They are not evidence that the organism
benefits.

## Interface for the Gate 1 owner

A consulting activity needs, from Activities/Scheduler, only:

- the verified outcome error of a job, attributed to (context, consumer,
  provider) or (context, coalition);
- one governed charge per step for `directory.drain_ops()` at a declared
  unit price;
- the cell's competence version when it changes (call `qualify`) and
  its retirement (call `retire`).

No temporary competing version of these hooks is added here.

## Pre-wiring audit of the hooks (2026-12-03)

Accepted as Gate 3 mechanism implementation (`b9dc910`), not Gate 3
closure. Audit of the three Activities hooks before any wiring:

| Concern | Finding at b9dc910 | Resolution (this revision) |
| --- | --- | --- |
| Competence-version attribution | Outcomes carried no version; a late outcome from an old version counted at full weight | `versions={cell: version}` on every record call; an outdated version counts at stale_weight |
| Outcome provenance / idempotency | A retried or replayed outcome counted twice | `outcome_id`; duplicates ignored, the id set persists in `state()` |
| Collective attribution | Coalition outcomes already credited only the coalition | Kept; now stated and tested |
| Lifecycle | qualify/retire existed | Tested: delayed outcomes after a change, descendants start unmeasured, retired history kept |
| Resource reservation and settlement | Work was only counted (`drain_ops`) | `charged()` runs the update inside `governed()`: cap reserved first, counted work charged, refused reservation leaves evidence unchanged, overrun charges the cap and refuses, a failed update pays for work done |
| Developmental pressure | signals() is read-only | Tested to leave state unchanged; growth stays with existing developmental decisions |
| Checkpoint recovery | Recall had no checkpoint | `OrganizationalRecall.state()/restore()`; a checkpoint taken mid-revalidation resumes identically |

One defect found and fixed during the audit: wrapping the charge in an
outer store transaction rolled the payment back when an update raised,
because Directory evidence lives in memory. charged() lets governed()
commit its own charge.

Hook contract for the Gate 1 owner, revised: each job reports
`outcome_id` (its scoped job key), the competence `versions` it started
with, and its verified error; Directory updates run through `charged()`
with a declared cap on the job's budget.

## Test record

Recorded separately, because they establish different things:

| Run | Scope | Result |
| --- | --- | --- |
| b9dc910 focused | Gate 3 + Directory + DevelopmentalMemory | 43 passed |
| b9dc910 full suite, in place | Included the parallel session's uncommitted concurrency work | 1016 run: 1014 passed, 2 failed (both in that uncommitted test) |
| This revision, focused | Gate 3 (26 tests) + Directory + DevelopmentalMemory | 54 passed |

The full checkout is not regression-green until the Gate 1 test passes.

## Open before qualification

- Wiring the opt-in path through Activities after Gate 1 concurrency.
- Real acquired competence from Gate 2. Synthetic competence descriptors
  are not acceptable in the final demonstration.
- Causal recall benefit: the same returning regime with recall on and
  off at matched expenditure (the 0.10 versus 0.49 figure compares a
  returning regime with an unfamiliar one, not recall on versus off).
- Integration tests through Activities once Gate 1 lands: concurrent
  consultation, competence change during an activity, delayed feedback,
  retirement, checkpoint recovery and recall, end to end.
- Matched-resource acceptance test (doc 113 / M7): the same persistent
  organism learns whom to consult, benefits from collaboration, retains
  that knowledge and lowers the cost of later problems, against an
  ordinary learner, a cache and independent cells.
- Persistence of Directory state in the live checkpoint (the Directory is
  not yet a runtime service).
- Default behaviour stays unchanged until that test earns adoption.
