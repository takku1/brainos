# Research Frontier — literature vs BrainOS gaps

Status: LIVING RESEARCH MAP. External claims are cited, not
adopted. Nothing here changes a protocol; it ranks what to test
next and names the BrainOS result each idea must beat.

## Where BrainOS stands (evidence, not aspiration)

- Allocation by marginal productivity beats fixed scheduling
  (1A/1B-R), and the monolith still wins the intent task at ~88k
  FLOPs (Intent-0.1). Development has not yet paid for itself.
- Communication, composition, and growth are all **priced and
  mostly negative** at current scale; teaching is the one
  conditional positive (E4, asymmetric histories only).
- Diversity is imposed by masking (B3), never discovered (B4).
- Goal formation is now a **frozen protocol** (doc 37, Goal-0 v1):
  the next evidence in the project comes from running it.

## Frontier 1 — Endogenous goals & intrinsic motivation

External: autotelic RL surveys knowledge- vs competence-based
intrinsic motivation for open-ended skill formation
([arXiv:2502.04418](https://arxiv.org/pdf/2502.04418)); active
inference with a learned "self-prior" produces goal-directed
behavior without external reward
([arXiv:2504.11075](https://arxiv.org/abs/2504.11075v2));
model-based intrinsic goals in embodied agents (3M-Progress,
[arXiv:2506.00138](https://arxiv.org/abs/2506.00138)).

BrainOS gap: Goal-0 (docs 35–37) is deliberately **reactive-only**:
diagnosis → objective → bounded investigation. Anticipatory and
exploratory goal formation are specified as entry criteria, not
built. The literature's warning applies directly: intrinsic drives
generate activity, and BrainOS's own degeneracy result (doc 29)
shows activity metrics lie. Any anticipatory extension must beat
doc 37's G1 fixed-rule and random-admissible controls at matched
spend — the same bar, not a new one.

## Frontier 2 — Expert collaboration without homogenization

External: MoE continual-learning work now removes shared parameter
spaces and task-ID routers, using expert communication and
confidence-weighted complementary specialization to fight
forgetting (Mixing Expertise with Confidence, ICML 2026,
[PMLR 306](https://proceedings.mlr.press/v306/forhad26a.html));
auction-based routing (Mixture of Bidders,
[arXiv:2512.10969](https://arxiv.org/pdf/2512.10969)) prices expert
selection explicitly but inherits router forgetting.

Relation to BrainOS: similar in aim (complementary experts,
less forgetting), different in mechanism. The MoE work routes by
learned gating or auction over fixed experts; BrainOS prices
per-cell marginal productivity (`GainPerCost`, doc 09) over
cells that learn, connect, and retire. Both lines agree that
diversity must be maintained against a homogenizing pressure;
they differ on where diversity comes from — imposed views
(B3, erased by equalization in B4) in current BrainOS evidence,
versus confidence-weighted posterior separation in the MoE work.
Experimental implication: **confidence-weighted complementary
specialization as an imposed starting condition that must then
survive equalization** is a testable B5-style follow-up, distinct
from adopting a new router. Auction pricing is comparable to,
not a replacement for, the existing hold/charge budget
machinery; a head-to-head would need a shared task and matched
spend.

## Frontier 3 — Relational learning & information economics

Covered in depth by [38 Relational track](38-relational-learning-track.md):
counterfactual contribution, causal influence `do(m)`, value of
information, partial information decomposition. The falsifiable
core: a learned communication policy must show positive
counterfactual gain **net of cost** against the doc 13/17
negatives. Until a masked-view harness exists (the E3 follow-up),
this frontier is measurement-limited, not idea-limited.

## Frontier 4 — The selector problem (internal, highest value)

From Intent-0.1 (STATUS, doc 22): development runs alongside
intent because every trigger is local. The named design target is
`V(m|s,g)` — expected intent value of a developmental operation in
state `s` under goal `g` — with doc 29's correction that the
objective must price waste, and doc 37's ruling that unknown value
is a state, not a zero. This is the only frontier whose success
changes the project's verdict; the others change its vocabulary.

## Ranked follow-ups (each needs its own prereg)

| # | Follow-up | Decides | Blocked on |
| --- | --- | --- | --- |
| 1 | Run Goal-0 v1.1 (docs 37+46) | Whether explicit diagnosis beats rules, chance, and direct action | Implementation only |
| 2 | Masked-view representation exchange (E3 follow-up) | Whether composition pays when solo views are insufficient | Consult-view harness semantics |
| 3 | `V(m\|s,g)` selector prototype vs local triggers | Whether development can become intent-directed | Goal-0 outcome (formation vs resolution split) |
| 4 | B5 test: imposed specialization that survives equalization | Whether diversity can be bootstrapped, not just imposed | Nothing; MEASURE-only design |
| 5 | Anticipatory goal formation (doc 35 §9 entry) | Whether predicted deficits justify pre-emptive development | Goal-0 G2 beating G1 twice (doc 37 §11) |

## Reading rule

A literature result enters BrainOS only as a **control to beat or
a mechanism to price** (doc 14 doctrine). Citation is not
adoption; adoption requires a prereg, a matched control, and a
verdict state in the sense of
[43 Glossary](43-glossary-conventions.md).
