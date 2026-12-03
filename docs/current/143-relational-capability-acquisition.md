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

These are not arbitrary-interruption qualification of the complete new loop.
The new driver still needs durable stage-resume/recovery testing, including cuts
between direct instrumentation and learner jobs. The earlier physical Activity
and Semantic Contracts crash evidence does not automatically cover this driver.
The parallel architecture proposal in ADR 0021 covers plain Runtime holding
recovery; integrate that shared foundation before qualifying this driver's
interruption behavior rather than introducing an S6-specific ledger/reconciler.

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
