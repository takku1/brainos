# ADR 0032: conventional two-hidden-layer candidates

Status: accepted for opt-in use, 2026-12-05. Extends ADR 0031.

## Decision

TinyNet accepts an integer hidden width (legacy) or a pair of positive hidden
widths, for example `TinyNet("candidate", 4, (32, 16), seed=7)`. A pair builds
input -> tanh hidden 1 -> tanh hidden 2 -> linear output, with the existing
learned input-mask logits. Unequal widths, full-batch gradients, training,
checkpoint import/resume, competence digests, inheritance and first-layer
widening/narrowing all support the dense second hidden layer. Residual
insertion into this dense form is explicitly unsupported rather than silently
mixing incompatible shapes.

With `topology=True`, the existing DevelopmentLoop also proposes `bottleneck`:
first width min(current width, 32), second width min(current width, 16).
Organization obtains teacher predictions before replacing the candidate's
weights, distills those predictions, and then uses the existing trial and
trained-continuation comparison. Failed proposals restore continuation;
ForestDevelopment meters teacher inference and candidate training and promotes
through the existing governed owner. This is a lossy acquisition opportunity,
not a function-preserving transformation and not an architectural reward.
The constructor supports other pairs, including (24, 24); the automatic search
uses a bounded proposal rather than exhaustively enumerating architectures.

## Alternatives, cost and qualification

Residual depth remains a separate exact-identity insertion option. Conventional
bottlenecks can reduce parameters but cannot generally preserve arbitrary
acquired functions exactly; teacher distillation plus held-out evaluation is
required. Do not force depth or infer competence from a parameter count.

4-32-16-1 has 705 dense parameters, plus 4 mask logits = 709 BrainOS parameters.
4-24-24-1 has 745 dense parameters, plus 4 mask logits = 749. Growth price
preflight includes second-layer connections; distillation teacher pricing
includes all dense/residual parameters. Default and legacy search stay intact.

Independent branching, more than two conventional hidden layers, matched total
resource tournaments with consultation/delegation, and lifetime maintenance
qualification remain outside this implementation. Current reserve enforcement
and trained-continuation comparison do not establish those economic claims.
No live run is rewritten or restarted.

## Verification

Numerical finite differences cover every dense task weight and mask logit;
checks also cover learning, parameter counts, resize pricing, legacy rollback,
snapshot independence/resume, rejected trials retaining expenditure, governed
promotion retaining live owner identity, and refusal before unaffordable work.
Revisit default activation only with independent workload evidence supporting
acquisition, execution and maintenance cost.
