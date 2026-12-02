# AEOD standalone engineering check

Follow-up: [121](121-integrated-epistemic-transfer.md) connects real SQL
observations, captured documentation, qualification and retained workflows.
Its cost advantage is matched by a simple cache; abstraction remains unproven.

Status: bounded engineering evidence, 2026-12-02. Mathematical input:
[discoverymath.md](../discoverymath.md), AEOD revision 2. Research context:
[119](119-integrated-developmental-inquiry-research.md). This document does
not promote AEOD into the implemented architecture or certify its full mathematics.

## Reproduce

```powershell
.\.venv\Scripts\python.exe tests\test_discoverymath.py --out results\discoverymath.json
```

The standalone file is also collected by `unittest discover`. It uses the
existing Runtime, PrimitiveExecutor and isolated `cognitive_slice` harness.
Temporary SQLite stores are closed and removed. No live database, population,
external source or qualification seed is used. Report output is JSON with
non-finite values refused. Engineering seeds 17201-17203 are reused smoke
seeds, not fresh qualification evidence.

Observed execution: **8 tests passed, zero failures/errors, 5.630 seconds**.
The generated local report is `results/discoverymath.json` (gitignored).

## What the output says

| Check | Observed result | Interpretation |
| --- | --- | --- |
| Information versus operational value | Perfect binary observation yields 1 bit in both cases, but EVSI is 0 for irrelevant information and 0.5 for decision-relevant information | Information quantity does not establish usefulness. At cost 0.1, relevant net value is 0.4. Do not add bits directly to utility or count the same benefit twice. |
| Noise | Independent noisy sensor has IG=0 and EVSI=0 | Surprising readings alone do not imply learnable information. |
| Independent EVSI reference | Posterior calculation matches exhaustive observation-contingent policy enumeration | Exact finite-case arithmetic is consistent; no claim about tractable open-world EVSI estimation. |
| Trajectory viability | Exact joint survival 0.8; product of marginals 0.81 | At a required 0.805 survival threshold, marginal multiplication gives the wrong admission decision. The source's path-history warning is necessary. |
| Specialization economics | Net value 197.3721; break-even horizon 3.5120; zero-discount value 320 | Reproduces the source's rounded 197.4/3.5 example. Low demand makes splitting negative. This is an analytical scenario, not measured fission benefit. |
| Evidence dependence | Eight equal-variance estimates at correlation 0.5 have effective count 1.7778; perfect correlation gives 1 | This equicorrelation formula is an estimator-variance result, not a universal conversion from citations to confidence. |
| Actual kernel settlement | 10 issued units -> 5 spent, 5 available, 0 held; audit balanced | A successful observation costs 3 and an attempted failed operation costs 2. An unregistered operation is refused before its callback can run. |
| Concept-to-competence path | Three concepts, post-learning reward 1.0 on each engineering seed | Learned distinctions change actual action predictions through the existing slice. This does not demonstrate language understanding or autonomous question generation. |

### Paired competence results

| Seed | Before learning | Concept arm after | Raw arm after | Coarse arm after | Spend per arm |
| --- | --- | --- | --- | --- | --- |
| 17201 | -0.3667 | 1.0 | 1.0 | -0.3667 | 198 |
| 17202 | -0.2333 | 1.0 | 1.0 | -0.2333 | 198 |
| 17203 | -0.3667 | 1.0 | 1.0 | -0.3667 | 198 |

The null world retains one concept and has no before/after gain. The source
slice supplies the probe sequence; it is not a discovered research workflow.
The test deliberately retains the competent raw control: **no superiority
over the equal-cost raw arm is demonstrated**. Extra concepts are not by
themselves an economic win. There is no basis here to create specialist cells.

## Reasoning review and interpretation fixes

No failing existing-source behavior was found by this selected test slice,
so no speculative production-code fix was made. The substantive correction
is to the conclusion one might otherwise draw: AEOD's formal definitions
and a successful concept arm do not establish the whole developmental loop
or the value of its organizational complexity.

Use the following conventions when making the source executable:

1. **Cost accounting:** declare whether each J already includes resource
   charges. Section 14's J is cost-net; do not subtract its recurring costs
   again when adapting section 11/19 candidate valuation. Transition costs
   must use the same utility conversion and be counted exactly once.
2. **Observation timing:** attach the active observation configuration and
   environment/model versions to each receipt. The source uses both current
   and next-observation notation; an implementation needs one explicit
   action/configuration/transition/observation order before inference.
3. **Viability:** define whether current time belongs to the survival event
   and initialize the augmented history flag accordingly. The source's
   augmented-state recursion is a proposed exact route; this test checks
   finite path enumeration, not an implemented general viability solver.
4. **Stability language:** indexed Lyapunov functions are mode-dependent;
   a common function is the special case shared across modes. Dwell-time
   bounds require concrete assumptions, rates, admissible resets and an
   actual function. No BrainOS stability guarantee follows from the notation.
5. **Probabilistic dependence:** maintain evidence roots and calibrated joint
   factors. Neither the effective-count illustration nor confidence labels
   substitute for an appropriate likelihood model.
6. **Scope of development:** capability composition can extend available
   procedures; it cannot grant authority, create an executable primitive
   merely from a text description, or establish an unobserved effect.

## Coverage and remaining implementation

| AEOD sections | Evidence supplied here | Still open |
| --- | --- | --- |
| 1-6: changing observations, epistemic structure, Bayesian models, rewrites, abstractions | Existing synthetic concept refinement affects competence | Adaptive instrumentation; typed hypergraph rewrites; general latent-state inference; model proposal/MDL qualification; protected cross-structure competence |
| 7: inquiry and frontier | Exact finite IG/EVSI and noise controls | Semantic question generation, frontier expansion and calibrated long-horizon value |
| 8-10: viability, policies, capabilities | Path-survival counterexample; actual authorized primitive settlement | General belief-space planning; policy refinement; environmental qualification of newly compiled procedures |
| 11-16: timescales, activities, workload, organization, communication, memory | Existing staged slice; restricted split economics and dependence example | Workload-driven allocation/fission; measured causal communication; adaptive multi-node workflows; dependency-aware recovery across the full organism |
| 17-23: ledger, switching, unified control and conditions | Real ledger success/failure conservation | Lifetime shared-resource reconciliation, calibrated candidate selection and concrete switching-stability proof |

The next discriminating experiment should use the mixed local-observation,
log and versioned-document replay described in doc 119. It should require
an unsupplied question to change a later checked action and compare that
benefit against simpler raw and supplied-question controls at matched total
cost. The current test is a necessary engineering foothold, not a replacement
for that experiment or a fresh scientific pass.
