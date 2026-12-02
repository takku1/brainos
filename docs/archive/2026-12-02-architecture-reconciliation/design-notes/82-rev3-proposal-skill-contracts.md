> Historical design note archived 2026-12-02. Read the [current architecture](../../../current/01-architecture.md) first. Original content retained; local links rebased.

# Rev3 Proposal + Skill Contracts (Rev2 §§07/09/16)

## Proposal (§07, §16 7-stage handoff)

```
Proposal { id, objective, candidate, effects, resources, deadline,
           preconditions, rollback, idempotency_key }
Lifecycle: proposed → prioritized → authorized → executed → verified → retained
           abandoned | blocked (with reason + expected vs measured outcome)
```

Rules: proposal never mutates; unknown benefit → bounded investigation, never
fabricated value; cognition cannot override authorization; charge attempted
work even on rollback; audit retention ≠ cognitive memory.

## Joint selector (§07)

Greedy value/cost fails for indivisible/complementary proposals. Reference:
small exact knapsack/set-packing over the feasible set (incl. no-op),
then distributed negotiation / bounded auctions. `regulation.select` keeps
its at-most-ONE signature and delegates ranking to the reference.

## SkillSpec (§09 executable contract)

```
SkillSpec { name, version, initiation I, policy pi, termination beta,
            cost, authority, validation, rollback }
```

Registry: versioned, tested skills only. Untested code and bare language
descriptions are NOT skills — they are hypotheses until `validation`
passes. Retain in 6 forms: params, declarative claims + evidence, episodic
traces, procedural skills, who-can-help, transient working state.

## §16 integration tests (acceptance)

1. Refused proposal → no external effect/mutation.
2. Crash after reserve/execute reconciles ONCE; pending verification survives.
3. Stale evidence / changed target / expired permit → revalidation.
4. Research/learning/consolidation/ops compete on ONE ledger.
5. Observed improvement ≠ causal attribution; missing = unknown.
