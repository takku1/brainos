# Motivational hierarchies and endogenous goals: extension to doc 31

Current vocabulary and implementation boundaries are consolidated in
[145](145-purpose-drives-goals-and-intentions.md). In particular, a drive is
pressure, a goal is a desired state, and an intention is an adopted commitment;
none of the names alone establishes autonomous motivation.

## Status

Extension investigation per the doc-31 brief, preserving doc 31
unchanged. Complements (does not duplicate) doc 32, which
records the hierarchy hypothesis, the kernel boundary, the
homeostatic reading, GST vocabulary, and the two-cycle model.
This document adds: the seven-function mapping, multi-level
selection economics, the fourth-space adjudication,
empowerment/option formalism, hierarchical active inference
mapping, status of the ten brief questions, and new
distinguishing predictions. No mechanisms, no protocol changes.

## 1. The seven functions, mapped to BrainOS status

| Function | BrainOS today |
| --- | --- |
| Motivation (why do anything) | implicit: authorized intent arrives externally; no endogenous drive representation |
| Goal formation (what to accomplish) | operator-declared only; no generation mechanism — largest gap, cf. doc 31 §4 |
| Planning (how) | absent as explicit search; Forest slot scheduling is allocation, not planning |
| Deficiency detection (what is missing) | partial: probe gaps, gate verdicts, divergences; no diagnosis layer |
| Development (how to acquire it) | implemented mechanisms, schedule-triggered, not intent-directed (docs 20–22) |
| Evaluation (was it worthwhile) | partial: local verdicts + retrospective intent linkage; no online credit |
| Goal revision (continue or abandon) | absent at every level; nothing is ever pruned for irrelevance |

The upper half of the table is the research program. Nothing in
the lower half substitutes for it.

## 2. Selection at every level, on different clocks

The developmental economy generalizes upward. Each level runs
selection over its own alternatives, on its own timescale, with
slower levels moving only on aggregated evidence (anti-churn:
a goal is not abandoned on one failure):

- goals (slow, per intent/epoch): pursue / suspend / abandon /
  reformulate, rewarded by intent satisfaction;
- strategies (medium, per regime/block): retain / revise /
  replace, rewarded by goal achievement rate;
- tasks (medium): perform / defer / replan;
- capabilities (fast, per tick/slot — exists: Thompson
  sunlight, rho ranking);
- relationships (fast-medium: edge gates exist);
- information (fast: probe schedules; retention unpriced —
  gap).

Timescale separation is itself the stability mechanism. A new
proposal here, not inherited from any cited literature: the
kernel's epoch cuts (already emitted on topology/manifest
change) are the natural slow clock — goal/strategy selection
ticks on epochs, capability selection ticks every slot.

## 3. New literature, checked positions

- Homeostatic RL (Keramati & Gutkin, NeurIPS 2011; eLife
  2014): reward ≡ drive reduction; maximizing reward ≡
  minimizing set-point deviation. Our loop already has this
  shape (0.99 target = set point; deficit = drive;
  V_learn = drive reduction per cost). What is missing is
  the allostatic half: anticipation. Smallest version:
  predictive pre-allocation already exists for demand;
  prospective capability preparation does not.
- Allostasis (Sterling): stability through change rather
  than set-point defense. Maps to regime anticipation and
  the slow cycle; no BrainOS mechanism yet.
- GST (Kruglanski et al. 2002; 2015 review): goals and means
  as networks with multifinality (one means, many goals),
  equifinality (many means, one goal), counterfinality (means
  serving one goal harms another). Adopted as measurement
  vocabulary in doc 32; extended here into a retirement rule
  (§5).
- Motivational psychology / SDT (Deci & Ryan): autonomy,
  competence, relatedness are descriptive claims about humans.
  Transfer to computation is marked speculative; the only
  adopted piece is bounded exploration with priced
  optionality (§4).
- Hierarchical active inference (Friston et al. 2015:
  expected free energy = extrinsic + epistemic value;
  multiscale planning literature): the principled version of
  "explore and exploit in one objective". Our staged gates
  approximate it crudely (explore stages, then exploit);
  a unified EFE-style objective is future work, explicitly
  not proposed now — premature unification is how
  architectures stop being falsifiable.
- Empowerment / option discovery (Klyubin et al. 2005:
  E(s) = max_p(a) I(S'; A|s); multi-agent extensions
  e.g. CoLLAs 2026): formalizes "keep options open" as
  channel capacity between actions and future sensor states.
- Goal reasoning (GDA loop, verified in doc 31 work):
  discrepancy → explanation → goal formulation →
  management. BrainOS has fragments of step 1 only.

## 4. Optionality, formalized enough to test

Hobby-equivalent = bounded prospective development, priced and
measured. Proposal: option value of a developmental action =
expected number of probe-intents satisfiable after it minus
before, over a FIXED probe set, bounded by the E0 allowance.
Full channel capacity is intractable and is not required; the
probe set makes it an assay, not a theory of everything.
Transfer (doc 31 E6) is the confirmatory test; a null result
constrains curiosity budgets downward. Counterfinality check
rides along: development that consumes shared budget while
serving no probe intent is flagged, not celebrated.

## 5. Retirement and substitution rules

- No capability retires without a demonstrated equifinal
  alternative (substitution set). This is the N3 lesson
  generalized: usefulness is relative to alternatives.
- Goals suspend (dormant, cheap to keep) before they retire;
  Lifecycle's dorm/wake distinction is the template, lifted
  one level up. Suspension needs its own cheap state —
  open design item.
- Strategies revise on aggregated evidence only (slow clock).
- Maintenance goals (integrity, conservation, readiness)
  compete in the same economy as development goals, with one
  asymmetry: kernel constraints are not biddable. No amount
  of budget may be spent to remove authorization checks.
  Purpose-conditional operation stays outside the market.

## 6. Fourth space: adjudicated for now

Recommendation: do NOT build four graphs. Start with one
typed-relation store — relations (subject, predicate,
object, evidence, confidence, samples) over node types
(intent, goal, task, knowledge, capability) — because every
load-bearing query in this program is a cross-space join
(gap detection joins G_T×G_K×G_C; motivation joins
purpose×goals), and the journal is already heterogeneous.
Separation is earned empirically: split stores only if
measured cross-kind queries fall below a threshold share of
workload. Unified first is also cheaper to falsify — one
query layer, one provenance scheme. Revisit if access
patterns diverge.

## 7. Status of the ten brief questions

1. Purpose vs instrumental goal: answered conceptually
   (authorized + persistent + non-tradable vs revisable
   hypothesis). Needs: purpose representation (open).
2. Purpose → strategies → subgoals: partial (decomposition
   as priced op, doc 32); generation mechanism open.
3. Goals as causal hypotheses: proposed with the
   data-sparsity problem flagged; smallest test = two-level
   hierarchy in Intent-0 (open experiment).
4. Recursive exposure: mechanism sketched; termination via
   priced gates (doc 32); deficiency-evidence link open.
5. Retain/revise/suspend/abandon: retention economics
   exists for capabilities; needs lifting to goals/
   strategies with suspension states (open).
6. Stop at sufficient: marginal rule stated; needs utility
   in comparable units (partially solved via bottleneck
   sensitivity).
7. Hobbies/optionality: formalized as probe-set option
   value + E0 bound + E6 transfer test (§4). Untested.
8. Immediate vs long-term: nested bandits with timescale
   separation (§2). Untested.
9. Unified framework: adjudicated for typed relations (§6).
10. Relational feedback in hierarchy: multifinality metric
    (per-cell × per-intent contribution matrix) proposed;
    needs a multi-intent setting (open measurement).

## 8. New distinguishing predictions

- P-M1: multifinality-weighted retention beats local-gain
  retention on multi-intent held-out satisfaction per flop.
  (Needs the multi-intent setting; until then, untestable —
  stated, not smuggled.)
- P-M2: an equifinal-substitution retirement rule retires
  ≥1 capability per long run with zero measured intent loss,
  vs never-retire accumulating dead weight.
- P-M3: probe-set option value predicts transfer
  performance (E6) better than LP alone; if not, curiosity
  budgets shrink to E0 minimum.
- P-M4: goal-suspension (dormant, cheap) recovers more
  future intent satisfaction per flop than goal-deletion
  plus rediscovery, in a changing-regime setting.

## 9. What this changes about the tracks

M1–M4 remain the capability-economics track. This document
defines the demand-origin track: why and when development
occurs. Relational intelligence stays separate. The three
converge where multifinality is measured — a node valuable
across intents is simultaneously a relational fact and a
motivational fact. That convergence point, not a merged
architecture, is the next integration milestone.
