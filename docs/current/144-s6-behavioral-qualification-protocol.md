# 144 S6 behavioural acquisition: frozen qualification protocol

Status: protocol. Frozen by `experiments/S6_PROTOCOL.sha256` before any held-out run.
Follows doc 143. The doc 143 schema-visible environments and their negative semantic
result stay as they are. This protocol adds environments where the schema does not
declare every rule.

## Question

Can BrainOS acquire useful, verified and reusable competence from an unfamiliar
environment by whichever method suits it? The methods are reading, probing, proposing,
retaining, or stopping. The question is not whether experimentation beats reading the
schema. Where the cheap method is enough, the cheap method should win.

## Environment (`demo/behavioral_estate.py`, `demo/behavioral_families.py`)

- **Enforcement.** Rules are enforced by the application logic in `apply` and the
  probe view, through state transitions. Nothing in the views names a rule, a family or
  a category.
- **Environment-private.** Definition and state are stored in the records `bx-definition`
  and `bx-state`. Rule primitives are member, unique, ordered, present, range, modulo,
  quota, registered and hidden (a keyed hash, unidentifiable), composed with all/when.
- **Learner views.** Each view is served as a governed Instruments observation at the
  prices shown:
  - catalog (1): entity names, columns and rows.
  - schema (2): only the declared constraint, if any.
  - docs (2): formal, vague, misleading or obsolete text, plus a neutral formal field.
    That field is absent for vague docs.
  - telemetry (3): logged attempts with outcomes, optionally noisy.
  - registry (2): the registered values, where such a component exists.
  - probe (4): would-be outcome of one write, without mutation.
- **Evaluator-only.** `oracle`, `evaluation_rows`, and the `representation` label
  (G1, E or none). Learner modules are checked statically against these in
  `tests/test_behavioral_estate.py`.
- **Instances.** They vary values, row counts and names, not only identifiers.
  Held-out seeds are derived as `sha256('s6-heldout-v1:<family>:<i>')`.
- **Development families (8).** Used for calibration: declared pair, undocumented
  ordering, documented uniqueness, vague range (outside G1), null, hidden
  (unidentifiable), misleading docs, and change after two writes.
- **Held-out families (11).** Authored before the freeze and never run by a learner
  before it:
  - conditional (outside G1)
  - documented quota (outside G1)
  - undocumented quota (outside G1)
  - registry membership (outside G1)
  - modulo (outside G1)
  - interacting constraints
  - schema plus hidden rule
  - obsolete docs
  - null with misleading docs
  - partially hidden
  - change to an interacting rule

## Learner (`demo/behavioral_development.py`, `demo/behavioral_inquiry.py`)

The learner is a composition of existing owners: Runtime, Purposes, Instruments,
Activities, SemanticProposer and governed jobs. No new controller, scheduler, registry
or ledger.

1. **Encounter.** Read catalog, schema, docs and registry (if present). Translate the
   formal statements into expression-language candidates ("informed"). Add retained
   rules, then the G1 grammar applied by role. All of these enter one FiniteModelSet
   (at most 128 candidates).
2. **Inquiry.** Pick the probe with the highest one-step EVSI under a design prior.
   Informed candidates carry half the prior mass. The prior is a design choice, not
   truth odds. A probe is bought only if its value exceeds `PROBE_COST`.
   `PROBE_COST` = declared probe flops / (1e6 flops per correct decision × 10
   expected uses). It was chosen on development families only.
3. **Verification.** Six independent rows, which the model set did not choose, are
   checked against the consensus. Any contradiction removes the members it
   contradicts, and inquiry resumes (at most 2 rounds). If verification still fails,
   nothing is retained and the learner abstains.
4. **Unsupported representation.** If no candidate survives, the learner records
   `unsupported-representation`.
   - With semantic access, it may ask for at most 2 rounds of at most 4 expression
     proposals. A proposal enters only by surviving every recorded observation, and
     then the same verification.
   - Without semantic access, it abstains.
   - The grammar is never extended with knowledge of held-out solutions.
5. **Propose.** The retained skill is the set of surviving members. It predicts only
   where they agree, and abstains elsewhere.
6. **Change.** A skill in use applies real writes. After the environment changes, the
   learner reopens acquisition from post-change evidence, offering its old rules as
   candidates that must be verified again.

## Arms (`tools/s6_qualification.py`)

All arms see the same views at the same prices. Only the evaluator sees truth.

| Arm | Description |
|-----|-------------|
| reader | Zero-probe schema and documentation reader (the mandatory baseline) |
| structural | G1 inquiry and verification, with no declarations and no model |
| adaptive | Declarations, inquiry and verification, with no model |
| retained | Adaptive on the next instance, with the previous instance's skill offered |
| semantic | Adaptive plus bounded, verified model proposals (pinned local model) |
| llm | Direct model labelling of every evaluation row, nothing retained |
| cache | Exact-match answers from telemetry plus as many random probes as structural used |
| oracle | Learnability reference; excluded from every deployable comparison |

## Metrics (reported per arm, family and instance; never pooled across units)

- **Correctness:** errors, false accepts, false rejects, and decided / cases (coverage).
- **Inquiry:** probes, observations by view, declared flops, wall time.
- **Model use:** semantic calls with prompt and output tokens, and provider duration.
- **Skill:** retained rules and storage bytes.
- **Change families:** stale errors before re-acquisition, errors after re-acquisition,
  and adaptation probes.
- **Abstention:** status (converged, no-positive-value, unsupported-representation,
  unverified).
- **Interrupted attempts:** count of unknown governed jobs.

## Frozen acceptance criteria (held-out)

A failure on any criterion is reported as a failure. No criterion is changed after the
freeze.

- **A1 Correct where learnable.** The adaptive arm has 0 errors on every held-out
  family whose label is G1 or none.
- **A2 Abstain where unsupported.** On families outside G1, adaptive without semantic
  access has at most 2 errors per instance. Coverage is reported.
- **A3 Reader comparison.** Where the reader has 0 errors, its cost is reported as the
  winner (simple suffices). Where the reader errs, adaptive must have fewer errors on
  that family.
- **A4 Semantic value.** The semantic arm counts as useful only where it decides more
  outside-G1 rows than adaptive with no more errors. Otherwise semantic assistance is
  recorded as having no measured value.
- **A5 Reuse.** Retained needs no more probes than adaptive on at least half of the
  related instances, with no added errors.
- **A6 Adaptation.** After change, re-acquired errors are 0 where the post-change rule
  is G1.
- **A7 Provider-disabled execution.** Every retained skill executes in the evaluator
  with semantic access disabled.
- **A8 No unnecessary investigation.** A family whose declarations are correct and
  complete costs adaptive no more than the structural arm.
- **A9 Recovery.** New execution and persistence paths keep the interruption guarantees
  of doc 143. This is checked by the sampled behavioural kill points in
  `tests/test_s6_recovery.py`.

## Development calibration record

Calibration ran on development families only, three seeds each, before the freeze.

- **Initial setting.** `PROBE_COST` was 0.25 with no verification step.
- **Failures on vague-range and hidden.** These families are outside G1. The learner
  confidently retained a wrong G1 rule: 74 and 136 errors out of 288.
- **Fix.** Independent verification rows were added, which took both families to 0
  errors with abstention.
- **Coverage loss.** A per-row exchange rate with no use horizon then dropped coverage
  on G1 families to 28–79%.
- **Final setting.** The stated horizon of 10 expected uses restored full coverage with
  0 errors.
- **Reader on development.** 0 errors on declared, documented, null and changing
  families. 102, 75, 151 and 131 errors on undocumented, vague, hidden and misleading
  families respectively.

### Defects found and fixed during development

- **Stale catalog on replay.** Replaying an earlier acquisition read the learner's
  current catalog, so verification rows changed on resume. Verification now reads its
  own encounter's catalog receipt.
- **Question key collision.** Question stages reused `question:N` across verification
  rounds, so a later round replayed an earlier answer and never reached reformulation.
  Each question is now its own attempt.

### Final development table

Errors, then decided / cases, over 3 seeds × 96 cases per family.

| Family | Reader | Adaptive | Semantic | Direct LLM | Cache |
|--------|--------|----------|----------|------------|-------|
| declared pair | 0, 288/288 | 0, 288/288 | 0, 288/288 | 119, 265/288 | 0, 23/288 |
| undocumented ordered | 102, 288/288 | 0, 287/288 | 0, 287/288 | 83, 215/288 | 0, 11/288 |
| documented unique | 0, 288/288 | 0, 288/288 | 0, 288/288 | 25, 163/288 | 0, 17/288 |
| vague range (outside G1) | 75, 288/288 | 0, 0/288 | 0, 0/288 | 89, 280/288 | 0, 15/288 |
| null | 0, 288/288 | 0, 288/288 | 0, 288/288 | 40, 288/288 | 0, 11/288 |
| hidden (unidentifiable) | 151, 288/288 | 0, 0/288 | 0, 0/288 | 95, 192/288 | 0, 11/288 |
| misleading docs | 131, 288/288 | 0, 288/288 | 0, 288/288 | 144, 263/288 | 0, 15/288 |
| changing | 0, 288/288 | 0, 288/288 | 0, 288/288 | 74, 285/288 | 0, 10/288 |

- **Adaptation.** On the changing family, re-acquisition took stale errors of 35, 40
  and 41 down to 0, using 12–13 probes per instance.
- **Retained skills.** Reuse needed 24–28 probes per family against 35–39 for
  adaptive, with no added errors.
- **Semantic assistance.** The model was called once per vague-range and hidden
  instance (about 360–420 prompt and 450–855 output tokens, 4–7 s each). No proposal
  survived verification, so the semantic arm abstained exactly like adaptive. On
  development, semantic assistance has no measured value.
- **Unnecessary investigation (negative, kept as found).** Where declarations are
  correct (declared pair, documented unique, null, changing), adaptive spends about
  20–24M declared flops on inquiry and verification. The reader reaches the same 0
  errors for about 0.1M. The learner cannot know in advance that the docs are correct.
  A3 scores this as a reader win.
- **Interruption.** The behavioural sweep at stride 20 covered 48 kill points over 950
  journal events. All 48 recovered the reference outcome. One uncertain application
  write (point 441) was rolled back with its receipt and not repeated.

Results go in doc 143 § Behavioural qualification after the held-out run.
