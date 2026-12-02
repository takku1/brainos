# 114 BrainOS 3 consolidation decision criteria

Status: working direction accepted, 2026-12-02; detailed adoption gates
remain conditional. The user authorized M0/M1 after the study; their
evidence is in [116](116-m0-m1-contract-repairs.md). Architecture direction
acceptance does not establish implementation or scientific efficacy.
[107](107-brainos3-architectural-audit.md) records baseline findings;
[111](111-brainos3-migration-plan.md) sequences proposed work.

## Separate the decisions

| Decision | Criterion | Current disposition |
| --- | --- | --- |
| Is a reconciliation study justified? | Real overlap or incompatible ownership/execution contracts, supported by code and evidence | Yes: A01-A09 and the research constraints justify a bounded study |
| Should the trusted kernel be replaced? | Demonstrated inability to meet requirements with bounded repair, and a tested superior replacement | No such evidence; retain kernel. M1 repairs are in doc 116; recovery boundaries remain open. |
| Should existing candidate and activity contracts be reused? | They cover the needed concepts with explicit extension gaps | Accepted as working direction; M1 repairs A04, while schema/competence differences remain conditional. |
| Should a common cognitive policy become the live default? | Engineering eligibility plus useful independent outcome at matched cost, with reversible migration | Not yet; development/acquisition/research remain partially connected |
| Should every mechanism be mandatory? | Each mandatory mechanism has demonstrated marginal value and no adequate cheaper alternative under its applicable conditions | No; latent transfer, Goal-0, Spiral and many catalogue policies remain conditional |
| Is "cumulative intelligence" established? | Lifetime purpose and retained-intelligence gates both pass against strong controls | No integrated lifetime result exists |
| Is a ground-up rewrite justified? | Incremental alternatives repeatedly fail a concrete requirement with discriminating evidence, and replacement risk/cost is lower | Not demonstrated; do not rewrite by architectural preference |

## Engineering eligibility

Before an integrated state-changing path can become a default:

1. Every persistent record, working state, decision and relationship has
   one named owner; no competing authoritative registry or duplicate
   resource ledger is introduced.
2. A01/A02 recovery/lifecycle obligations have execution-backed evidence
   on the actual composed path. Restores preserve clocks, RNG, artifacts,
   pending dependencies and spending; incompatible checkpoint cuts fail
   explicitly. Exactly-once external effects are not assumed.
3. A03/A04 have failing-before/passing-after regressions; unknown values,
   incomparable units, feasible alternatives and failure accounting are
   handled explicitly.
4. New operations have authority/version checks, bounded admission,
   cancellation, stale-participant invalidation and terminal/unknown
   outcomes. Callback termination assumptions are documented and tested
   where controllable.
5. Readouts remain pure under polling/interleavings; proposed forecasts,
   observed outcomes and causal savings are not conflated.
6. Existing frozen protocols/runners and legacy arms remain accessible.
   Shared mechanism changes have parity or explicitly versioned semantics;
   old results are not relabeled as new runs.

Passing unit or integration tests satisfies only their exercised
conditions. The 639-test baseline is valuable but does not prove these
new whole-organism obligations. Code inspection, recorded prior tests,
new isolated probes and proposed checks must retain separate labels.

## Scientific and operational acceptance

Use [113](113-brainos3-lifetime-benchmark.md) after its explicit freeze.
The FULL ecology must clear the primary matched-cost purpose gate;
cumulative development additionally needs the retained-intelligence
comparison. Reject selection by cell count, graph complexity, ARI,
traffic, test count or hypothetical lifetime curves.

Adoption also requires that the contract/adapter overhead fit the
declared resource budget and not erase its useful outcome gain. Every
new owner or schema boundary needs a demonstrated necessity; a smaller
adapter or typed reference is preferred when it achieves the same
observable result. Thresholds for acceptable overhead must be frozen
with the comparison rather than invented after measurements.

Move to a disposable new run or preserved copy first. A live migration
requires its own compatible-state and restore drill; the present study
is not that authorization. Reversal preserves charges, history and
qualified retained artifacts, and disables the new selection path.

## Stop and revisit rules

If P0 invariants fail, stop promotion and repair the failing boundary;
do not interpret utility from invalid runs as success. If concept-assisted
acting cannot beat raw acting, retain concepts for the functions they
actually demonstrate. If reuse costs more than relearning, keep ordinary
learning. If fission or consolidation loses to continuation, keep the
current organization. If the integrated arm is inconclusive or negative,
retain the baseline and publish the result; the research hypothesis
survives without mandatory architecture expansion.

Reopen an architectural choice only when its assumptions change or a
named gate produces discriminating evidence. ADR 0009 is accepted as
the working direction with immediate M0/M1 authorization. That decision
does not waive later implementation, safety, scientific or migration gates.

The two M1 contract defects have an execution report; historical audit
findings remain intact rather than being retrospectively rewritten.
