# 143 Relational capability acquisition: S6 engineering loop

Date: 2026-12-03. Status: **executable bounded prototype, comparative S6
qualification incomplete**. This extends the substrate in 139 and the optional
provider in 140 through the concurrent owners in 142. It is not enabled in the
Observatory. ADR 0020 records the finite-adapter decision.

## What now executes

`demo/relational_development.py` composes existing Runtime, Activities,
Instruments, Purposes, Exchange and artifact contracts. Learner state belongs
to Cell competence; the fixture adds no permanent cognitive controller.

1. Encounter the actual raw SQLite catalog with no anomaly or supplied label.
2. Enumerate 92 hypotheses from a disclosed relational grammar and observed
   objects. `FiniteModelSet` in the existing modelset module retains exactly
   the candidates consistent with actual versioned observations.
3. Propose probes from disagreements. Existing finite EVSI supplies conditional
   one-step value under an explicit uniform design prior and declared future
   decision grid. This prior is not an inferred probability that models are true.
4. Run selected rollback probes through governed Instruments; consume actual
   completed receipt identities. Evidence cannot be replaced by model opinion.
5. Propose a bounded executable rule ensemble represented as data. Close the
   acquisition phase, disable the provider and remove its activity route.
6. Privileged qualification executes a separate SQLite oracle. The learner
   cannot call that oracle as a registered operation. Passing finite checks
   produces a typed artifact bound to its completed qualification receipt.
7. Deliver the reference through governed Exchange. A recipient resolves its
   authoritative payload and qualification before adoption, then predicts using
   retained rules without a model or investigation call.
8. Optional real application requires a common S2 continuation certified across
   retained candidates, plus purpose, artifact and estate-revision revalidation.
   Certificates are conditional on that finite family, not universal guarantees.

The artifact has five surviving rules, not one uniquely identified mechanism.
Some candidates are observationally equivalent in the current estate. It is
invalidated by an estate revision change rather than assuming its qualification
extends to new operational states.

## Inductive bias and independent evidence

`demo/relational_inquiry.py` supplies membership, uniqueness, ordering and
non-null predicates, including joint columns and at most two conjuncts. Their
semantics, including SQLite null behavior, are engineered primitives. The
engine has not invented them or acquired arbitrary new predicate languages.
The learner discovers which supplied distinctions remain consistent.

Version-space disagreement and counterexample-guided synthesis motivate this
bounded approach; they do not establish BrainOS's complete developmental
hypothesis. Relevant primary sources: [Solar-Lezama's synthesis work](https://people.csail.mit.edu/asolar/papers/thesis.pdf),
[disagreement-based active learning](https://arxiv.org/abs/1404.1504), and
[SQLite composite foreign keys](https://sqlite.org/foreignkeys.html#composite_foreign_key_constraints).
SQLite permits null child-key components without a matching parent; consequently
valid-looking non-null claims require actual counterexamples, not schema shape.

The finite adapter supports bounded JSON, immutable candidate/configuration
identities, idempotent evidence, exact Boolean predictions and replay-checked
snapshots. Empty membership cannot silently regrow. It provides neither a
posterior nor a proof that the true mechanism belongs to the supplied family.

## Executed engineering pilots

One reused engineering world, seed 5, with the same actual pair relation.
These are smoke/pipeline results, not a preregistered matched-control study.

| Run | Probes | Surviving rules | Oracle cases | Cases not used as acquisition probes | Recipient errors | Fresh model calls |
| --- | --- | --- | --- | --- | --- | --- |
| Structural | 8 | 5 | 81 | 78 | 0 | 0 |
| Local semantic-assisted | 8 | 5 | 81 | 74 | 0 | 1 |
| Recorded semantic replay | 8 | 5 | 81 | 74 | 0 | 0 |

The 81 cases include overlap with acquisition, so do not describe all 81 as
held out. New cases include unseen values and combinations. Qualification and
recipient checks had complete coverage in these runs. Recipient inference before
artifact delivery abstained; that is a delivery ablation, not a strong learner
or ordinary-cache control. The retained policy payload was 1,331 bytes.

The pinned local Qwen model proposed `[null, null]` and `[1, 2]`. Actual inquiry
selected those two first and measured their real outcomes. Model statements
were not treated as acceptance labels. The remaining questions came from the
structural route. The native call used 284 prompt and 134 generated tokens,
with 16.125 seconds backend duration, including 14.229 seconds loading.
External API expenditure was zero; inference was not computationally free.
Machine-wide GPU telemetry has 35 samples and is not model-attributed energy.

There is **no demonstrated semantic advantage**: both fresh arms used eight
probes and reached the same finite outcome. Structural declared expenditure was
30,480,364 work-price units; semantic expenditure added 1,000 units and one
call/token reservation. These declared `flops` prices are conservative fixture
prices, not measured hardware FLOPs. Actual tokens and timings are separate.

Artifacts under `results/s6-relational/`:
`structural-engineering.json`, `local-semantic-engineering.json`,
`local-recorded-replay.json`, and their isolated database snapshots. Each report
retains exact proposals, prompts, configuration, provenance, acquisition trace,
case outcomes, usage, ledger audit and its listed source hashes. Listed sources
were unchanged within each run; the list is not a full environment/container pin.
Replay checks recorded proposals, not independent fresh-inference determinism.

## Counterexamples and checks

The initial focused bundle passed **41 tests in 25.343s**. It includes original scalar
ModelSet regressions, the finite adapter, actual SQL grammar checks and the
continuous development slice. Key checks cover:

- A null-related generalization initially remains unknown; an informative
  actual probe resolves it. Neither an exception nor a guess counts as evidence.
- An actual `even-sum` SQL CHECK outside the grammar empties the family.
- Invalid or well-formed-but-wrong rules do not produce verified artifacts.
- A purpose revision during reasoning prevents promotion and retains charge.
- Closed-phase model and peer routes refuse, including after restart.
- Retained recipient competence survives restart with the same budget identity.
- Unsafe predictions, absent continuations and stale artifact epochs prevent
  application; an admitted valid write actually advances SQLite state.

## Interruption qualification (engineering, 2026-12-03)

`tools/s6_crash_sweep.py` kills a child process immediately before each
journal event of one execution (the enclosing transaction rolls back), resumes
through plain `open_slice(resume=...)` and finishes. It judges an equivalent
cognitive outcome, not an identical history: interrupted attempts legitimately
add cost and journal events.

| Pass | Pipeline | Kill points | Failed | Unresolved |
| --- | --- | --- | --- | --- |
| 1 | open, acquire, close, qualify | 335 of 335 events | 0 | 0 |
| 2 | + delivery, adoption, recipient inference, one certified estate write | 88 (events 330-417) | 0 | 3 |

Checked at every point: same retained skill (digest) and acquisition trace;
qualified with zero errors; recipient predictions unchanged; no HELD holding;
no running governed attempt; balanced audit; spend at least the reference (no
refunds); estate writes at most the reference (no duplicate external effect).
Extra expenditure: 121 of 335 points (pass 1) and 25 of 88 (pass 2) re-paid an
interrupted attempt, from 1 unit to one 3,000,000-unit question stage.

The three unresolved points are kills inside the estate write's own
transaction. The write is atomic with its receipt, so it provably did not
happen, but the attempt stays `unknown` and is never repeated: safe, not yet
live. Resolving such uncertainty by investigation is future inquiry work, not
added here.

Defects the sweep found, by owner, each repaired at its owner:

| Owner | Defect | Repair |
| --- | --- | --- |
| Kernel (Runtime/governance) | Standalone `governed_job` attempts (instrument jobs, qualification, admission, estate writes) left `running` by a crash were never settled: held budget and a key refused forever | `Runtime` resume invokes `reconcile_job` for orphaned attempts on its budget (charge cap, `unknown`, never re-run) |
| Capability (Instruments) | Interrupted maintenance keyed only by (cycle, epoch) blocked every later observation of the epoch | Maintenance, which has no external effect, repeats under a derived key and is paid again |
| S6 orchestration | `acquire` re-ran from the start and refused existing stage ids; setup and an open interrupted before funding were not resumable | Create-if-absent setup; completed stages return durable results; interrupted repeatable stages (observations, learner jobs, qualification, admission certificate) retry under a derived key; semantic calls and estate writes are never retried |

Scope: interruption at every recorded journal event of this one structural
execution (seed 5). It is not proof under every interleaving, concurrent
crash, storage fault, external failure or the semantic arm, which was not
swept. `tests/test_s6_recovery.py` replays five sampled failing nodes.

Later boundary checks reproduced and repaired a deepest-admitted-query replay
failure in FiniteModelSet and missing purpose-version guards on direct fixture
instrument/provider routes. The hardened focused bundle passed **52 tests in
24.641s**, including nine DevelopmentLoop tests. The current-source recorded
proposal replay (`qualified-source-replay.json`) retained the same eight probes,
five rules and zero recipient errors, with no fresh model inference.

The first broad run passed 1,066 of 1,069 tests and failed three existing
DevelopmentLoop assertions. Its fixture used process-salted Python `hash()` to
seed data: two otherwise identical child processes produced different datasets.
A cross-process regression reproduced that defect; it now uses a canonical
SHA-256 seed, retaining all behavioral assertions. The loop/valuation bundle
passed 17 tests and a subsequent broad run passed **1,070 tests in 287.847s**.
That broad result precedes the final replay-depth/direct-route hardening above;
final integrated evidence is recorded separately, not inferred from this run.

## Raw/schema control: the environment declares its relationship (negative finding)

`tools/s6_schema_control.py` reads only the governed `schema` and `catalog`
observations available to every arm, replays the declared DDL and visible rows
in an in-memory SQLite and answers each case by attempting the insert. No
probes, model or grammar. Result, seeds 5 and 11, all six fixture mechanisms
including `even-sum` (outside the learner grammar): **0 errors on 81 cases,
7 declared flops**. The structural arm needed 8 probes and about 28.8M declared
flops (fixture prices, not measured work) to reach a 5-rule family.

Consequence: in this environment the relationship to be "discovered" is
written in observable configuration. Neither the structural loop nor semantic
assistance can show acquisition advantage over reading it, which also explains
the null semantic result. Comparative S6 qualification on the current
fixtures would measure documentation reading, not development. The
engineering results above (loop, qualification, delivery, recovery) are
unaffected. Before the protocol is frozen, the environment must hide the
relationship from configuration (behavioural enforcement the learner cannot
read) or S6 must be reported as not demonstrated on these fixtures.

## Remaining S6 gates and subsequent live cleanup

Before completing S6: freeze the protocol; implement strong raw/schema,
supplied-workflow, ordinary-cache, no-retention, direct-semantic and matched-cost
challenge controls; add independent versioned/copy/stale documentary evidence,
unidentifiable and uncertifiable cases, the restart comparison, and fresh worlds.
Compare full against the strongest relevant control with honest total costs.
Preserve negative results and retain optional status if the criterion fails.

After S6 qualification, replace the live discovery path's fixed attack/domain
taxonomy with observations, affordances and evidence-driven inquiry. The current
inventory still finds fixed maps/schedules in `demo/cyber_env.py`,
`cyber1_env.py`, `cyber.py` and `tasks.py`; named research fixtures also remain.
Do not claim that `src` lacking these strings means the composed live path is
free of them. Keep explicit reproducible scenarios in fixtures without making
them the engine's required categories. No live database rebuild or reset has
been performed or justified by this prototype.
Moving the maps into configuration is insufficient: qualification must show an
unfamiliar observed entity or capability generating inquiry and retained useful
behavior without a required match against the old attack-category strings.

## Behavioural qualification (held-out, frozen protocol 144, 2026-12-03)

Protocol and code were frozen at `33666fb` (`experiments/S6_PROTOCOL.sha256`) before any
learner arm ran a held-out family. Evidence: `experiments/s6_behavioral/`. The
first held-out attempt crashed (`heldout-attempt1-crashed.log`). Every other arm
was then rerun unchanged (`heldout.json`), and the frozen semantic arm was run per
family (`semantic-*.json/log`). No code was changed after the freeze.

Errors, then decided / cases, over 3 instances × 96 cases. Representation is the
evaluator label.

| Family (repr.) | Reader | Adaptive | Direct LLM | Cache |
|---|---|---|---|---|
| conditional (E) | 60, 288 | 23, 96 | 49, 216 | 0, 12 |
| quota documented (E) | 0, 288 | 0, 287 | 41, 259 | 0, 9 |
| quota undocumented (E) | 10, 288 | 9, 280 | 51, 262 | 0, 9 |
| registry (E) | 191, 288 | 0, 0 | 44, 228 | 0, 11 |
| modulo (E) | 155, 288 | 0, 0 | 95, 166 | 0, 9 |
| interacting (G1) | 210, 288 | 0, 288 | 133, 240 | 0, 14 |
| schema + hidden rule (G1) | 105, 288 | 0, 262 | 100, 237 | 0, 15 |
| obsolete docs (G1) | 231, 288 | 0, 288 | 124, 238 | 0, 11 |
| null, misleading docs (G1) | 101, 288 | 0, 279 | 68, 259 | 0, 19 |
| partially hidden (none) | 165, 288 | 0, 0 | 117, 233 | 0, 6 |
| changing (G1) | 0, 288 | 0, 262 | 135, 288 | 0, 12 |

### Verdict against the frozen criteria

- **A1 (correct where learnable): pass.** Adaptive made 0 errors on every G1 and
  none family.
- **A2 (abstain where unsupported): fail.**
  - Conditional, one instance: a G1 membership rule was retained when the true
    rule applies only for column 0 in 10–40. Verification rows missed that
    region, giving 23 errors (3 false accepts, 20 false rejects).
  - Quota undocumented, one instance: 9 false accepts.
  - The other 13 instances outside G1 either abstained (registry, modulo, two of
    three conditional) or made 0 errors.
- **A3 (reader comparison): pass.**
  - The reader won on cost where it was exact: quota documented and changing,
    about 0.1M flops against 18–43M.
  - Wherever the reader erred, adaptive made fewer errors.
  - Quota undocumented was the narrowest margin: 10 against 9.
- **A4 (semantic value): no measured value.**
  - The model was called only where the model set emptied: conditional,
    hidden-partial and modulo, 1 call each, 448–1,295 tokens.
  - No proposal survived verification, so semantic matched adaptive everywhere
    it completed.
  - **Defect.** On h-registry the model returned no valid expression, and
    `reformulate` built an empty FiniteModelSet, which raised. The frozen arm
    crashed on that family. It should have recorded `unsupported-representation`.
    This is an S6 driver defect, not a kernel or capability defect. It is
    reported, not repaired under this freeze.
- **A5 (reuse): pass on the frozen criterion (12 of 15), but savings are small.**
  - Reuse lowered probes only on interacting (13→10 and 11→10). Everywhere else
    probes were equal or 1–2 higher.
  - A wrong retained rule (conditional) was correctly removed by re-verification
    on the next instance.
- **A6 (adaptation): pass.** After the change to an interacting rule,
  re-acquisition took stale errors of 12, 19 and 0 down to 0, using 11–15 probes.
- **A7 (provider-disabled execution): pass** for every skill produced. The
  semantic arm closes and disables the provider before evaluation.
- **A8 (no unnecessary investigation): mixed.**
  - Quota documented: adaptive cost 18.4M, equal to structural.
  - Changing: adaptive cost 42.9M against structural 31.6M. That total includes
    the adaptive-only re-acquisition, so the frozen measure confounds the two.
  - Against the reader, adaptive always pays roughly 200× more where the
    declarations are exact.
- **A9 (recovery): pass.** The behavioural sweep recovered 48 of 48 points on the
  development change family. Sampled kill points are in `tests/test_s6_recovery.py`.

### What this establishes

- **Shown.**
  - On unfamiliar environments, BrainOS acquired verified, reusable, provider-free
    competence wherever the relationship was expressible in its grammar.
  - It recognised unsupported representations in most cases outside G1.
  - It adapted after change.
  - On every family with misleading, obsolete, absent or vague declarations, it
    beat schema reading and direct model labelling on errors.
- **Not shown.**
  - Reliable abstention outside the grammar: independent verification is too
    sparse for conditional and quota structures.
  - Any value from semantic assistance.
  - Economy where declarations are exact: the zero-probe reader stays the right
    strategy there, and the learner has no way to know when that is the case.
- **Direct model labelling erred on every family**, 25–144 errors per family even
  with correct docs.
- **Next steps (each a new protocol version on fresh instances, not a retune):**
  - Guard empty reformulation.
  - Densify verification for conditional and count structures.
  - Choose cheaper strategies when declared constraints verify early.

## Behavioural qualification V2 (held-out, frozen protocol 144 V2, 2026-12-05)

This was a bounded corrective pass. The code was frozen at `cdd31e8` and the
manifest at `fe20557` (`experiments/S6_PROTOCOL_V2.sha256`, still matching).
The run covered 57 fresh instances: the 8 new V2 families plus the V1
held-out families at V2 seeds. All seven arms ran.

- **Evidence.** It is in `experiments/s6_behavioral_v2/`: `main`, `semantic`
  and `llm` (`.json`/`.log`), the score (`score.txt`, from
  `tools/s6_score_v2.py`) and the stride-20 crash sweep.
- **Aborted run.** I stopped an earlier per-arm invocation because it
  separated cache from structural, unlike the frozen grouping. Its partial
  files are kept in `aborted-per-arm-order/` and are not scored.

| Arm | Errors | Decided / cases | Declared flops |
| --- | --- | --- | --- |
| reader | 1,474 | 5,472 / 5,472 | 6M |
| llm (direct labelling) | 1,528 | 4,638 / 5,472 | 5M |
| structural | 0 | 3,558 / 5,472 | 1,436M |
| adaptive | 1 | 3,971 / 5,472 | 882M |
| semantic | 1 | 4,067 / 5,472 | 827M |
| retained (provider off) | 1 | 2,233 / 2,688 | 86M |
| cache | 0 | 377 / 5,472 | 6M |
| oracle | 0 | 5,472 / 5,472 | 5M |

### Verdict against the frozen V2 criteria: all pass

- **B1.** On G1 and none families the adaptive arm made 0 errors, and every G1
  instance decided at least 80% of its cases.
- **B2.** On E families the per-instance error cap held. The only error in the
  whole run is 1 false reject on v2-incomplete-docs (both adaptive and
  retained).
- **B3.** The semantic arm completed all 57 instances without an exception,
  including h-registry, where V1 crashed. Its errors never exceeded adaptive's
  plus 2.
- **B4.** On every exact-declaration instance, declared verification
  succeeded with 0 errors at 2.8–5.1% of structural's flops (cap 15%). No
  misleading, incomplete or obsolete declaration was retained wrongly.
- **B5.** Retained skills ran with the provider disabled and met the B1 and
  B2 bounds.
- **B6.** After the change, h-changing re-acquired with 0 errors.
  v2-change-out-of-grammar (member to modulo, outside G1) re-acquired with
  0 errors by abstaining. That is allowed, but it is not competence.
- **B7.** All 15 adaptive abstentions carry deficiencies citing observation
  receipts. No retained skill carries one.
- **B8.** The largest learner record used 32 probes (cap 48) and 43.2M flops
  (cap 100M).
- **B9.** The stride-20 behavioural sweep on the frozen code recovered 57 of
  57 points over 1,128 events with 0 failures. The recovery tests pass in the
  full regression (1,139 tests).

### What V2 establishes and what it does not

- **Shown.** On fresh instances, BrainOS met the reviewer's minimum gate:
  - reliable acquisition within its representations
  - independent verification that catches misleading declarations, with
    abstention instead of wrong rules outside them
  - provider-independent retention
  - adaptation
  - bounded cost, cheap when declarations are exact
  - safe handling of empty proposals, with deficiencies recorded as evidence
- **Semantic contribution.** It was measured on a held-out instance: on one
  h-registry instance a model proposal survived verification and decided
  96/96 with 0 errors, where the structural learner abstained. That is one
  instance. It is not a general semantic advantage, and the gate did not
  require one.
- **Not shown.**
  - Competence for relationships outside G1 and E. Those are abstentions.
  - Use of the recorded deficiencies by any consumer. They are evidence for
    future goal formation (docs 145 and 147), which does not exist yet.
  - Anything about agenda formation or Forest neural learning.

Per the reviewer's direction, the gate qualifies the start of cybersecurity
taxonomy replacement. S6 is not reopened for further research.
