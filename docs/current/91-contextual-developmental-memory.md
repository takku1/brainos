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

- The demo does not yet CREDIT savings (reuse and avoidance), so
  retention runs on the prior; crediting needs a counterfactual
  estimate of reacquisition and trial cost.
- No confirmatory evidence yet. Memory-1 (prereg needed): a
  non-stationary world where retired approaches regain utility;
  arms no-memory / unit-only / failure-only / full, matched compute
  and storage; measure repeat-failure rate, reacquisition cost,
  forward/backward transfer, false-suppression rate, and storage +
  retrieval overhead against end-to-end outcome.
