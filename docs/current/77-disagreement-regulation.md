# Disagreement as Developmental Pressure (doc 77)

Status: IMPLEMENTED (core, unit-verified on synthetic cases); not
yet wired into the live demo or tested as an experiment. First
piece of doc 71 A1 (developmental selector). Code:
`src/brainos/cognition/regulation.py`; tests:
`tests/test_regulation.py`.

## Principle

Disagreement between cells creates developmental pressure; it does
not by itself create a cell. Growing on every uncertainty would
inflate the population without improving intelligence (doc 76 saw
this live: 10 cells added and 10 removed, 15 competitions that
kept both). The organism needs **actionable coherence, not
unanimity**: it acts on weighted support while keeping dissenting
interpretations for later learning.

## Diagnosis (measured, domain-free)

`diagnose(preds, outcomes, act, contexts)` classifies one window:

| Situation | Measured signal | Diagnosis | Responses (cheapest first) |
|---|---|---|---|
| Difference without consequence | actions agree ≥ 90%, error acceptable | conserve | abstain |
| Agree but consistently wrong | actions agree, best error > inadequacy bound | alternative-approach | seek information, alternative approach |
| Information missing | < 50% outcomes observed, or disagreement unexplained | seek-information | seek information |
| One cell less accurate | best cell wins ≥ 65% of disagreements and is adequate | reweight | reweight |
| Both right under different conditions | different per-context winners, each ≥ 10% better there | specialize | specialize (route by context) |
| Persistent, nobody adequate | disagree and best error > inadequacy bound | unresolved | seek information, spawn experimental |

"Inadequate" defaults to explaining under half the outcome
variance. Disagreement counts only where the resulting **actions**
differ (`act`), so numeric noise is not conflict.

## Selection and the growth condition

Responses are records of the shared candidate contract (benefit ±
uncertainty, costs, risk, named estimator). `Regulator.select`:

- chooses the highest positive net value among affordable
  candidates, ties to the cheaper one;
- growth (spawn experimental, alternative approach) additionally
  needs `G = E[ΔV] − C_growth − C_maintenance > 0` and the same
  conflict to be unresolved for `persist` consecutive windows;
- unknown benefit is not zero: an affordable non-growth response
  gets a bounded trial; growth is never a blind trial;
- otherwise it abstains (conserve) and records why.

`coherent_action` picks one action by weighted support and returns
every dissenting cell with its interpretation.

## What this does not yet do

- It is not in the live loop; the demo's devops still fire by
  fixed priority (doc 76).
- Estimators (benefit, uncertainty, cost per operation class) are
  supplied by the caller; calibrating them from realized outcomes
  (as the research service does per domain) is next.
- "A persistent disagreement between populations produces a new
  population" is not implemented; the diagnosis works per conflict
  key, which can be a cell pair or a responsibility group.
- Development-0 (doc 71): the experiment that tests whether this
  selector beats fixed-priority rules, random choice and an oracle
  on outcome per flop. It needs a fixture with known deficiency
  types and a prereg before evaluation seeds.
