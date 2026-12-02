# Contextual Developmental Memory (doc 91)

Status: IMPLEMENTED (core + live demo). Core:
`src/brainos/cognition/devmemory.py` (DevelopmentalMemory; domain-
free). Users: `ecology/responsibility` (router), `ecology/organization`
(archived cells), `cognition/development` (DevelopmentLoop trials),
demo observatory (prune/suspend traces, recall for new cells,
eviction). Tests: `tests/test_devmemory.py`.

## Concept

Retired, pruned or failed learning units leave compressed, indexed
traces with the conditions of their success, failure and retirement,
so history shapes future development without keeping inactive units
in computation or inference.

| State | Where | Cost |
|---|---|---|
| Active / dormant | Organization / Forest | full compute (dormant: none, restorable) |
| Latent trace | DevelopmentalMemory | storage only; never executed |
| Evicted | gone | none |

Trace kinds: **unit** (compressed weights + keys served + error
profile + why it left; restorable), **failure** (an operation that
did not pay in a context; soft penalty), **success** (counter-
evidence that weakens failures).

## Research basis (what each design choice rests on)

| Design choice | Basis |
|---|---|
| Latent, restorable unit traces instead of deletion | Silent engrams: memory traces inaccessible to normal cues remain intact and can be reactivated directly (Ryan, Roy, Pignatelli, Arons & Tonegawa 2015, *Science*). Archived/frozen modules for reuse (Rusu et al. 2016, progressive networks). |
| Keep diverse, even suboptimal, traces | Quality-diversity archives keep stepping stones that regain value under new objectives (Mouret & Clune 2015, MAP-Elites). |
| Failures as negative knowledge | Tabu search's short-term memory of recent moves prevents cycling (Glover 1989). |
| Penalties are soft and context-bound, never hard bans | Extinction is new, context-dependent inhibitory learning, not erasure; the original association renews in other contexts (Bouton 2004). Inhibitory engrams gate expression while preserving the trace (Barron, Vogels, Behrens & Ramaswami 2017). |
| A successful re-test weakens the failure trace | Retrieved memories become labile and are updated (reconsolidation; Nader, Schafe & LeDoux 2000). |
| Selective, utility-gated retention; fast indexed store beside a slow learner | Complementary learning systems (McClelland, McNaughton & O'Reilly 1995; Kumaran, Hassabis & McClelland 2016). |
| Protect acquired competence when relearning | EWC (Kirkpatrick et al. 2017), GEM (Lopez-Paz & Ranzato 2017), replay (Lin 1992; Rolnick et al. 2019). Here realized as restore-then-train (recall), not a parameter penalty. |

## Mechanics

- **Compression:** weight snapshots rounded to 3 decimals (measured
  smaller; deterministic).
- **Context:** responsibility keys (Jaccard ≥ 0.5 to match), optional
  error profile, optional environment epoch (failures never transfer
  across epochs: a changed world re-opens the search).
- **Penalty** = confidence × 0.5^(age / half-life); `should_skip` only
  above 0.5, and every 4th query re-tests anyway (periodic re-
  evaluation). A re-test that succeeds multiplies the failure's
  confidence by 0.25 and counts a **false suppression**.
- **Retention:** V = E[S_reuse + S_avoid] − C_retain − C_retrieve,
  estimated from savings the caller credits (prior until evidence);
  traces with V < 0 are evicted, then lowest-V beyond capacity.

The context-conditioned objective in the concept note (L_total =
L_current + λ_p L_protect + λ_n L_negative) is realized
operationally rather than as a loss term: protection by recall-
before-relearn, negative knowledge as a selection penalty on
developmental operations. A parameter-space protect term (EWC-style)
is a candidate for later work.

## Live engineering smoke (seed 5001, 200 cycles; not evidence)

16 repeat attempts of reverted routing moves skipped, 5 periodic
re-tests, 3 false suppressions (re-tests that paid: the
over-constraint guard firing as intended), 6 new cells seeded from
archived traces, 13 low-value traces evicted, state checkpointed.

## Limits and next experiment

### Audit follow-up: evidence and bookkeeping

The core memory, responsibility router and Organization developmental loop
now carry explicit trial identifiers. Re-reporting a retained evidence id
does not refresh failure confidence or its decay clock; an unattributed
repeat cannot refresh it either. Each failure remembers at most 64 ids.
This is bounded replay deduplication, **not proof of statistical independence**:
callers must still ensure distinct trials do not reuse the same observations.
Replays older than the retained id window cannot be detected here.

A success still weakens matching failures, but counts as a false suppression
only when its exact operation, key signature, epoch and attempt id link it
to an admitted periodic retest. Tokens are single-use; a failed retest
consumes its token too. Router pending trials and memory retests survive JSON
checkpoints. Old checkpoints load with no attributed pending retests.
The historical smoke's reported **3 false suppressions were counted under
the broader old rule and do not establish successful suppressed retests**.

Query counters and pending retests are each capped at trace capacity, with
oldest entries discarded first, and orphan metadata is pruned on trace
eviction and checkpoint restore. Forgetting a counter can restart its
exploration schedule under capacity pressure; the default four-query retest
schedule is otherwise unchanged. Trial/evidence ids are caller-supplied
strings, scoped to that memory's run; they are not global provenance proofs.

Failure matching now indexes candidates by kind, operation and epoch,
retaining insertion order and the original Jaccard context filter. A skip
decision reuses one match list for strength, attribution and usage accounting.
The index rebuilds on restore/eviction and does not change checkpoint format
for existing traces. Unit recall scans unit candidates; no general retrieval
speedup or learned retention economics is claimed.

The regression checks cover unrelated successes, duplicate evidence, exact
and single-use retest attribution, failed retests, bounded metadata, eviction,
legacy/JSON restore, indexed context matching and router confirmation across
a checkpoint. These are engineering checks, not Memory-1 evidence.

Verification: 23 memory/router/development-loop tests passed. A broader
469-test run had one acquisition-policy floating-point equality failure in
concurrently added code; it was not a green full-suite result. After that
test was corrected on disk, 61 focused acquisition, discovery, memory,
development-loop, checkpoint, Observatory specification and telemetry tests
passed. Raw logs: `results/dark-memory-audit-tests.log` and
`results/dark-memory-focused-tests.log`. `git diff --check` passed. The
running Observatory was not restarted, and no confirmatory experiment was
run for this change.

### Recall and credit follow-up

[ADR 0003](../adr/0003-memory-recall-and-credit.md) records the selection and
credit contract. Recall now filters an optional caller compatibility
predicate before ranking. Key similarity and explicitly requested profile
closeness retain their scores; ties favor greater valid error coverage,
lower archived error, fresher evidence, then stable identifiers. NaN,
infinite, negative, boolean and missing error values do not count as measured
competence. Without a caller profile, archived competence now resolves equal
key matches instead of insertion order. These errors can still be stale or
measured on different probes; this is a selection heuristic, not proof of
future transfer.

The live created-child path supplies its existing weight-dimension check as
the predicate. A high-ranked incompatible ancestor no longer hides a usable
one. The trace is still followed by governed training, and no reuse savings
are credited merely for copying weights. Unit recall uses the existing index
to exclude failure/success buckets. Eviction keeps the index when it removes
nothing, avoiding an unnecessary rebuild and orphan scan.

Avoidance credit now divides one caller-estimated saving among matching
failures, conserving the total. A missing match or missing/non-unit reuse id
earns no credit. Negative/nonfinite savings are rejected before mutation.
The core developmental loop's avoided-trial cost is still an estimate based
on earlier trial expenditure. The live router supplies no counterfactual
trial or reacquisition estimate, so its retention economics remain prior-led.

This slice passed 28 memory/router/development-loop tests and 21 isolated
checkpoint, Observatory specification and telemetry tests. The live fixture
confirms a usable ancestor is selected past an incompatible candidate and
that no unmeasured reuse credit is created. Integration log:
`results/memory-recall-integration.log`. These are focused checks; no new
full-suite or confirmatory Memory-1 result is claimed.

- The demo does not yet CREDIT savings (reuse and avoidance), so
  retention runs on the prior; crediting needs a counterfactual
  estimate of reacquisition and trial cost.
- No confirmatory evidence yet. Memory-1 (prereg needed): a
  non-stationary world where retired approaches regain utility;
  arms no-memory / unit-only / failure-only / full, matched compute
  and storage; measure repeat-failure rate, reacquisition cost,
  forward/backward transfer, false-suppression rate, and storage +
  retrieval overhead against end-to-end outcome.
