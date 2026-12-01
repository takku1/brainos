# BrainOS Unified Core Development & Integration Roadmap

Status: LIVING PLAN. No scientific execution authorized; no
implementation wholesale; no demo-policy changes. Preserves all
evidence and correction records (docs 37/46/47/48/49/50-
traceability). Untracked cyber/telemetry/task working-tree files
are not modified by this round.

## 0. Direction

Purpose precedes organization. The organism encounters
deficiencies in fulfilling an enduring authorized purpose,
develops the knowledge, capabilities, and organization to
address them, and retains what earns its cost. Core tracks:

Application purpose → cognitive regulation → developmental
economy → developmental organization → trusted kernel.

## 1. Implementation baseline (Gate A input)

Kernel (`store`/`authority`/`budgets`/`contracts`): established.
`Budgets` mints operator-only, `carve`/`hold`/`charge`/
`release` conserved, `audit` monitor-only. `spending`
(`development.py`) is the shared reserve→compute→charge→
journal path used by Forest phase1/train/growth/teach and
Goal-0 `_governed`. Ecology: `TinyNet`/`EdgeAdapter`/
`gating`/`topology` substrate; `Forest` sync harness
(`run_cycle`, phase1 reserve-first + causal gate + permit,
`teach`/`consider_growth` matched controls, label-blind
deploy). Measurement (`complement`/`valuation`) is pure and
caller-owned. Runtime composition
(`Runtime`/`Scheduler`/`Medium`/`Cell`/`Lifecycle`) exists but
the live demo builds `Forest` directly and never steps the
scheduler/lifecycle path (telemetry COVERAGE self-reports
not-wired). `goal0_seq` is the governed cognitive loop;
`goal0.py` is the deprecated retrospective checkpoint.
Demo-only (never src): division controller, task UCB,
telemetry, cyber SOC translation, economics probes.

## 2. Goal-0 verification (commit 10b8287 + this tree)

Independently verified in source: causal `Env.step` boundary
with suffix-mutation and cause-relabel full-trace invariance
tests; G2 `initial → investigate → revise_posterior →
_g2_from_posterior` uses only executed evidence keys;
candidate α=0.45 probed, promoted iff gain>0, no-probe→no-
promotion; per-episode carved CEILING with spend read back
from the kernel record (`spend == kernel_spent`); refusal
paths release/no-evidence/degrade; Wilson rule; quiet
restraint scores 1.0; matched no-resolution reference;
persisted beliefs + 100-tick traces; spent/sealed refusal;
calibration hash+generator enforced. Minor gaps noted in
verification: G1 A3/A4 lack doc-46 dissociation/sign checks;
`resolution_success` operative semantics is post≥ref for all
active resolutions (doc-50 prose narrower). Engineering
validation only (seeds 500–519). Scientific verdict still
pending fresh-seal authorization. Verdict: engineering PASS,
science NOT YET RUN.

## 3. Unified core specification

One loop, runtime-real: purpose → observe (Env/causal) →
believe (calibrated posterior, UNKNOWN rejection) →
investigate (governed, ≤3, ≤2,500) → revise (executed
evidence only) → value (`V=W·E−C`, W=2500, sensitivity
1250/5000) → execute inside permit→hold→charge→journal →
evaluate vs matched reference → retain (promote/rollback,
expenditure kept). Deficiency kinds: missing info, wrong
knowledge, weak prediction, weak capability, bad
representation/plan/coordination, scarce resources,
infeasible demands, obsolete goals, none-actionable.
Responses: adapt, investigate, reason, retrieve, communicate,
teach, candidate-train, expand, consult, reorganize, defer,
report. Small complete loop first; expand on evidence.

## 4. Dependency map

store → authority+budgets → development.spending →
scheduler+medium+cell+lifecycle AND seasons/controls +
nets/edges/gating/topology → forest (phase1/2, teach,
growth) → complement/valuation (measurement only) →
goal0_seq loop → demo orchestration (translation only).
Nothing in demo may add src semantics.

## 5. Phased plan & gates (revised per Gate A, doc 53)

Cognitive research (Goal-0 certification → fresh-seal
evaluation → persistence) and runtime engineering (substrate
→ scheduler/lifecycle → valuation) proceed on PARALLEL tracks
with dependency gates, not one linear A→E sequence.
Experimental constants (W, thresholds, caps) stay local to
their experiments; only contracts generalize. Gate E
criteria: G2>random AND G2>G1; D1 descriptive (v1.2) — no new
pass conditions via consolidation. Minimal persistence
fixture precedes broad integration.

A. Kernel freeze: audit balanced, spend==kernel, refusal
   paths tested. (Met for goal0_seq; extend to live paths.)
B. Population substrate wired through spending+permits with
   causal gate + matched controls green.
C. Scheduler/lifecycle/Runtime live (dorm/wake/retire
   invoked; COVERAGE not-wired→live).
D. Valuation fold-in: single allocator; V(m|s,g)/V(a)
   prototype vs fixed/random/domain baselines.
E. Goal-0 fresh-seal run (n=80/60-primary; G2>G1+D1;
   W sensitivity; formation vs developmental split).
F. Masked-view E3 + B5 survival + anticipatory entry
   (G2-beats-G1-twice).
G. Complementarity preconditions (1B-C H1–H6) before
   cooperation spend.
H. Multi-episode persistence + v1.3 scoring.
Each gate: prereg, fresh seals, kernel-governed spend,
matched controls, journal trail. Stop on red.

## 6. Cyber findings → core questions

Division-at-cooldown → is division evidence-driven and does
creation earn its cost. 82% coordination spend + equal-funded
solo win (0.148 vs 0.149–0.173, ~3.9× cost) → VOI and
recipient-benefit per charged flop. Low differentiation
(corr 0.68–0.92, compidx ~0) → conditions for complementary
competence before cooperation pays. UCB task bias (65/46) →
separate competence/value/urgency/uncertainty/risk; derive
tasks from diagnosed deficiencies. Store growth → reclaim
validated paths only. No causation claimed from live runs.

## 7. Redundancies & doc collision

(a) `goal0.py`/`exp_goal0.py` retired to checkpoint-only;
`goal0_seq`/`exp_goal0_seq` canonical. (b) Three population
mechanisms (demo division spawn vs `grow` widen-only vs
never-invoked lifecycle) converge on Runtime.open_forest +
scheduler/lifecycle/teach before new mechanisms. (c) Three
execution paths (Forest sync vs Scheduler async vs Runtime
E7) converge on the Runtime path. (d) Parallel harnesses
(task UCB, cyber translation, economics probes, intent
variants) share one Forest harness. Docs: two files share
number 50 (`50-goal0-traceability.md` tracked,
`50-cyber-ecosystem-demo.md` untracked, plus untracked
`51-cyber-economics-investigation.md`). This round does not
rename or modify the untracked track: cite as
`50-goal0-traceability` vs `50-cyber-ecosystem-demo
(untracked)`; owner to renumber the cyber track (52+ free).

## 8. Ruling

Integrate now: kernel, spending, scheduler/lifecycle/Runtime
composition, gating/topology, valuation fold-in, goal0_seq,
complement measurement. Experimental (flags/demo only):
joint edges, dynamic discovery, E5 growth, demo division,
task UCB, cyber SOC mapping, intent01 diagnosis.
Retire/defer: retrospective goal0, frozen intent0 (intent01
canonical), batch runners as evidence mains not live paths.
Scientific execution stays disabled pending review
authorization. Next milestone: one complete causal cognitive
cycle with each stage demonstrably causing the next
(E→ evidence changes belief → belief changes action →
action produces measurable outcome).
