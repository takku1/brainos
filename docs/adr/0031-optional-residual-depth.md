# ADR 0031: optional residual depth under the comparative owner

Status: accepted for an opt-in implementation slice, 2026-12-05.

## Context and decision

TinyNet previously had one tanh hidden layer, learned input-mask logits,
and grow/shrink operations. ForestDevelopment already mirrors weights,
meters attempts, compares trained continuation, and governs promotion.
Extend that owner rather than introducing another topology controller.

`DevelopmentLoop(..., topology=True)` (also a ForestDevelopment keyword)
adds deepen, flatten and shrink candidates to saturation responses. Default
controls retain their original response list. No live run or saved model is
rewritten and depth is never mandatory.

Deepening appends h + tanh(W h + b) with W=b=0. This is exactly identity
at insertion and supports trainable nonlinear composition afterward. Dense
identity followed by tanh is not identity: ordinary Net2DeeperNet's
idempotent-activation condition fails here. See
[Net2Net-style transformation constraints](https://cdn.aaai.org/ojs/11709/11709-13-15237-1-2-20201228.pdf)
and [Network Morphism](https://proceedings.mlr.press/v48/wei16.pdf).
This is a direct implementation of the mathematical residual construction;
no donor implementation or dependency is imported.

Blocks are serialized with weights, included in competence digests and
parameter counts, inherited by snapshot import, and removed by restoring
legacy snapshots. Rollback preserves expenditure. Width changes resize block
matrices too; narrowing remains a lossy proposal requiring held-out evidence.
Flattening removes a final block and must strictly improve held-out loss;
growth uses the existing margin. Observatory exposes widths, residual count
and parameter count without mutating the organism.

## Alternatives and limits

Mandatory depth adds unearned cost. Fresh dense deep networks abandon learned
competence. Plain identity tanh insertion changes outputs. Residual identity
insertion gives a bounded compatible first option. At width H each block costs
H*H+H parameters, so this is not a parameter-reduction claim. TinyNet includes
input-mask logits: 4-134-1 has 805 dense parameters plus 4 mask parameters.

This slice does not implement arbitrary unequal hidden widths, independent
internal branches, learned skip selection, or distillation into a smaller deep
network. Split/merge and external consultation/delegation keep their existing
owners. A single matched-cost tournament across all those alternatives and a
qualified maintenance/horizon utility model remain open. Current comparisons
use the existing training schedule and reserve cap, not equal total FLOPs or
lifetime costs. Do not enable by default or claim economic qualification on
these checks. Budget starvation remains an independent issue.

## Verification and revisit

Require identity insertion, numerical gradients through multiple blocks,
learning, legacy recovery, deep snapshot independence, parameter accounting,
and existing comparative-owner tests. Revisit default activation only after
independent workload evidence and matched-resource comparisons justify total
acquisition, execution and maintenance costs. No architectural-complexity reward
is introduced.
