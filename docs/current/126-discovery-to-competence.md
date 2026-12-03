# 126 Discovery to Forest competence: staged adapter and raw comparison

Current status (2026-12-03): adapter and experiment merged into `main`
(`ed62f6d`). The adapter remains opt-in and is not wired into the live
Observatory. Frozen results/protocol below are unchanged. The conjunctive
fallback repair in doc 128 is in progress and is not a new qualified result.

Date: 2026-12-02. Executes doc 121 "Next executable packages", item 3, originally on
branch `agent/competence`. The protocol below was written and committed
**before** any evaluation seed ran. Results follow in a later section and a
later commit. This is an engineering experiment on a synthetic cyber
stream, not certification of discovery or of the live organism.

## Why a new world

The live concept learner (`demo/observatory/discovery.py`) discovers
distinctions over the discovery Estate's source codes. That is a different
world from the one the cyber Forest learns. Wiring those Estate concepts
into Forest cells would connect two unrelated environments. The general
connection is the same `ConceptRefiner` (used read-only, unchanged), applied
to an observable descriptor that the Forest's own contexts carry. The live
procedural cyber stream exposes no such descriptor, so this package tests
the adapter on a dedicated stream and leaves live wiring for integration
(see Integration).

## Adapter (`src/brainos/ecology/competence_adapter.py`)

Domain-free. Per context, the caller supplies a *signature*: a flat mapping
of attribute names to values (observation schema, never hidden truth).

- **Keying.** `concepts`: each attribute is a `ConceptRefiner` scope; the
  evidence is each live cell's held-probe loss on the context, recorded as
  outcome `-loss` under action `cell id`. The routing key is the tuple of
  concepts of the scopes with at least two active concepts. An unseen
  combination of seen values maps to an existing key. `raw`: the key is the
  exact signature (the tabular control).
- **Stages.** `off` (default): native Forest behaviour, nothing measured,
  charged or journaled. `observe`: measure every cell on the context's
  probe *before* it trains and record the evidence (shadow). `route`:
  deploy the lowest-loss cell among remembered contexts with the same key,
  else `Forest.deploy_choice()`. `curriculum`: each key owns one cell
  (preferring a cell no other live key owns) and only that cell trains on
  the key's contexts (`Forest.run_custom_cycle(trainees=...)`).
- **Governance.** Measure, refine, route and deploy each run through
  `kernel.governance.governed` (permit, hold, execute, charge, release,
  journal `competence-adapter`). Execution is pure; adapter state is
  committed only after the charge. A refused hold leaves it unchanged.
- **Costs.** Measurement is charged as inference: probe samples x sum of
  cell parameters, plus a declared bookkeeping proxy (remembered contexts
  x cells). Refinement is declared as rows x keys^2 per scope; route and
  deploy are declared at 8 flops a decision (x(1+attributes) for the
  factored fallback). These are declared proxies, not processor counts.
- The refiner's alternating train/validation split aliased (value, action)
  pairs in doc 121. The adapter rotates the cell order per observation so
  every pair lands on both sides (regression test).

## Protocol (preregistered)

**World** (`demo/discovery_competence.py`, `SignatureCyber`). Four telemetry
channels as in the cyber Forest; risk is a weighted sum of the existing
`g1`, `g2` and interaction terms. Three hidden families: identity-led
(1.0, 0.2, 0.1), host-led (0.2, 1.0, 0.1) and inverted (-0.6, 0.6, -0.1),
with per-context jitter of ±0.1 and noise 0.05. The signature has `sensor`
(6 values), `site` (4) and `vendor` (3), 72 composite keys. A hidden
per-world split puts 36 composites in training and 36 in an unseen set;
both cover every attribute value.

- `structured`: family = hidden function of sensor (two sensors per family).
- `null`: family drawn per context, independent of the signature.
- `conjunctive`: family = (sensor class + vendor class) mod 3. Every single
  attribute's marginal profile is uninformative (boundary condition).

**Evaluation contexts** come from a private stream with fresh handles:
`unseen` = each unseen composite twice (72 contexts); `seen` = 36 draws from
training composites. 100 samples each. Deployment is label-blind (signature
or handle only). Metric: mean MSE of the deployed predictor over contexts.

**Arms.** Forest arms share one 40-cycle native warm start (asserted by a
weight digest), then each draws on its own 10,000,000-flop continuation
budget until the next cycle cannot be afforded (a pre-check against an
upper bound on that cycle's charges).

| Arm | Training | Deployment |
| --- | --- | --- |
| `adapt` | curriculum by discovered concepts | concept key, else global best |
| `adapt-route` | native Forest pick | concept key, else global best |
| `raw-key` | curriculum by exact signature | exact signature, else global best |
| `raw-factored` | same trained Forest as `raw-key` | exact signature, else per-attribute-value evidence |
| `raw-forest` | native continuation | `deploy_choice(handle)`: unseen handle -> global best |
| `raw-model` | one shared TinyNet on telemetry + one-hot signature, full batch | same model |
| `raw-model-sgd` | as `raw-model`, minibatch 16 | same model |

The shared models get the warm-up spend plus the continuation budget, and
train on the whole block (train and probe, 43% more labels per context).
`raw-model-sgd` uses a stronger optimizer than the Forest cells are
allowed. Both choices deliberately favour the controls.

**Calibration (engineering seeds 12690-12692 only).** Adapter:
`complexity_cost` in {0.002, 0.005, 0.01, 0.02} x `refine_every` in {8, 16}
on structured and null worlds. Chosen: 0.01 / 16 (stable neighbourhood;
0.02 / 8 failed on two seeds; no false informative scope in null).
Shared models: hidden {6, 12, 24} x lr {0.05, 0.1, 0.2, 0.5} x epochs, full
batch, and hidden {6, 12, 24} x lr {0.05, 0.1, 0.2} x epochs {1, 3} x batch
{16, 48} minibatch. Chosen: full batch h6/lr 0.2/6 epochs; minibatch
h6/lr 0.1/1 epoch/batch 16. Frozen `CONFIG` digest **14db1ef14cf7c0d6**.
Source SHA-256 at freeze: adapter `a29494f4...62db4d6ad`, runner
`18f0f8a3...ca65fa2`.

Engineering dry run (same seeds, not evidence), mean MSE:

| World / split | adapt | raw-model-sgd | raw-factored | raw-key | raw-forest |
| --- | --- | --- | --- | --- | --- |
| structured / unseen | 0.0297 | 0.0345 | 0.2267 | 0.3439 | 0.3363 |
| structured / seen | 0.0278 | 0.0306 | 0.0299 | 0.0299 | 0.3152 |
| null / unseen | 0.3462 | 0.4674 | 0.3411 | 0.3527 | 0.3546 |
| conjunctive / unseen | 0.4075 | 0.5543 | 0.3563 | 0.3531 | 0.3982 |

**Evaluation seeds:** world seeds 12600-12609 (ten), never used before.
All three world kinds, all arms, one run each. No change to code or
configuration after this commit; any deviation is reported as such.

**Primary endpoint (H1).** Structured world, unseen split. For each primary
raw arm R in {`raw-forest`, `raw-key`, `raw-factored`, `raw-model-sgd`},
paired per-seed difference d = MSE(adapt) - MSE(R) and relative difference
d / MSE(R).

- *Adapter beats raw* only if, for every R, the 95% paired t interval of d
  lies entirely below 0 **and** the mean relative reduction is at least 10%.
  Requiring all four is an intersection-union test; no multiplicity
  correction is needed.
- *Equivalent to the strongest raw arm* if the 95% t interval of the
  relative difference against the raw arm with the lowest mean lies
  within ±10%.
- *Raw better* if that interval lies entirely above 0; otherwise
  *inconclusive*.

A 10,000-resample percentile bootstrap interval (RNG seed 126) is reported
beside each t interval. If the two disagree on a verdict, the t interval
decides and the disagreement is reported.

**Secondary (descriptive unless stated).**

- S1, known keys: structured / seen, adapt vs `raw-key`. Doc 121 found
  concepts equal to raw tabular learning on known keys. That result is the
  reference; equivalence margin ±10% relative.
- S2, no harm: null / unseen, relative adapt - `raw-forest` upper t bound
  below +10%. Count of seeds with any informative scope (false distinction).
- S3, boundary: conjunctive / unseen. Prediction: the adapter does not beat
  `raw-forest` (marginal discovery cannot find the distinction).
- S4, discovery accuracy: adjusted Rand index of sensor concepts vs hidden
  family (structured), and the rate of informative distractor scopes.
- S5, routing alone: `adapt-route` vs `raw-forest` on structured / unseen.
- Compute: every arm's continuation spend is at most its budget and its
  audit balances. Cycles and contexts consumed are reported because
  equal compute buys different numbers of contexts.

**Interpretation limits fixed in advance.** One synthetic stream with three
families and a 3-attribute schema; four cells; TinyNet full-batch learners.
Signatures are given schema, and per-attribute scoping is an engineered
prior that the factored and shared-model controls also receive. A win in H1
would show that discovered groupings make Forest routing and practice
generalise to unseen composite keys at matched compute here. It would not
show autonomous discovery of schema, live-organism benefit or D3
qualification. A loss or tie is a valid result and will be reported as
such.

## Results (evaluation seeds 12600-12609)

Ran once at the frozen configuration (each report's `config_digest` is
`14db1ef14cf7c0d6`). No code or configuration changed between the protocol
commit `e147ab6` and the run. Reports: `results/dc126/evaluation-*.json`.
Intervals are paired over 10 seeds: t (df 9) and 10,000-resample bootstrap.
Negative d means the adapter has lower error.

### H1, structured world, unseen composite keys (primary)

| Arm | Mean MSE | adapt - arm, d [t95] | Relative [t95] | Adapter better |
| --- | --- | --- | --- | --- |
| `adapt` | **0.0325** | | | |
| `raw-model-sgd` | 0.0416 | -0.0092 [-0.0154, -0.0029] | -20.3% [-31.5%, -9.0%] | 9/10 |
| `raw-factored` | 0.2384 | -0.2059 [-0.2427, -0.1691] | -85.9% [-88.5%, -83.3%] | 10/10 |
| `raw-forest` | 0.3467 | -0.3142 [-0.3521, -0.2763] | -90.4% [-92.4%, -88.5%] | 10/10 |
| `raw-key` | 0.4392 | -0.4067 [-0.5288, -0.2847] | -91.6% [-94.1%, -89.2%] | 10/10 |
| `raw-model` (full batch) | 0.3238 | -0.2913 [-0.3473, -0.2353] | -89.5% | 10/10 |
| `adapt-route` | 0.3389 | -0.3064 [-0.3642, -0.2486] | -89.9% | 10/10 |

Bootstrap intervals agree in sign for every contrast (against
`raw-model-sgd`: d [-0.0149, -0.0046]).

**Verdict under the preregistered rule: the adapter beats raw.** Every
primary contrast's t interval lies below zero, and every mean relative
reduction is at least 10%. Against the strongest control, the
minibatch shared model, the margin is small in absolute terms: 0.009 MSE,
about four times the noise floor of 0.0025. The interval's upper end
(-9.0% relative) reaches inside the 10% practical margin, so the
practical size of that one contrast is not established beyond the mean.
The deployed cell's error (0.0325) is within 0.0003 of the best cell in
hindsight (oracle 0.0322): on unseen keys, routing is nearly perfect and
what remains is the cells' own competence.

### Secondary

- **S1, known keys (structured / seen).** adapt 0.0323, `raw-key` 0.0349,
  `raw-model-sgd` 0.0342. Relative adapt - `raw-key`: -3.7% [-25.9%, +18.5%],
  5/10 seeds. No difference was detected, but equivalence within ±10% is
  not established either. The doc 121 result stands: on known keys,
  discovered distinctions give no measurable advantage over raw tabular
  learning. The gain is confined to keys the learner never saw.
- **S2, null world.** adapt - `raw-forest` relative on unseen:
  -2.1% [-10.2%, +6.1%]; the upper bound is under +10%, so the no-harm
  criterion holds. In 0 of 10 seeds did any scope become informative
  (no false distinction).
- **S3, conjunctive boundary.** As predicted, no gain: adapt - `raw-forest`
  d +0.0114 [-0.0059, +0.0288] on unseen. In 10 of 10 seeds no scope became
  informative. **Not preregistered but material:** on *known* keys in this
  world the adapter is far worse than raw tabular learning (0.298 vs 0.031,
  10/10 seeds). When marginal discovery finds nothing, concept keying
  collapses every context onto one owner cell, while exact-signature keying
  still specializes. Discovery failure has a real cost, and a deployment
  should keep a raw-key path for known signatures.
- **S4, discovery accuracy.** Sensor concepts match the hidden families
  exactly (ARI 1.0) in 10 of 10 structured seeds. A distractor scope also
  became informative in 4 of 10 (site 3, vendor 1). That split the key
  space further but did not measurably hurt deployment (oracle gap 0.0003).
- **S5, routing alone.** `adapt-route` 0.339 vs `raw-forest` 0.347 on
  unseen: routing over generalist cells barely helps. The effect comes
  from the curriculum stage: training routed by discovered concepts
  specializes Forest cells, and routing then finds them.
- **Compute.** Every arm stayed within its budget and every audit balanced.
  Forest continuation spend was 9.92-9.996 M of 10 M flops; the shared models
  spent 13.31 M (warm-up plus continuation). Equal compute bought different
  amounts of data: adapt 182 cycles (222 contexts including warm-up),
  `raw-key` 186, `raw-forest` 120, `raw-model-sgd` 420 contexts with 43%
  more labels each. Data exposure does not explain the H1 result: the
  closest control, `raw-model-sgd`, saw the most data.

### Interpretation limits

- One synthetic stream, three families, a three-attribute given schema,
  four cells of 41 parameters with full-batch descent. The shared-model
  control is limited by its learner at this budget (hidden 6 won
  calibration; wider nets were worse). A better optimizer, a larger
  budget or a different architecture could close a 0.009 gap; none was
  tested.
- Per-attribute scopes are an engineered prior. The factored and
  shared-model controls receive the same factorization, but the boundary
  world shows the adapter cannot find distinctions that live only in
  interactions.
- What is supported here: discovered groupings, fed into Forest training
  (curriculum) and deployment (routing), make Forest competence carry over
  to unseen composite observation keys at matched compute, beyond
  exact-key, factored-evidence, native and shared-model raw learning.
  Not supported: autonomous discovery of the schema, benefit on known
  keys, benefit in the live organism, D3 qualification, or any
  organizational claim.

## Integration

The adapter is new code and is not wired into the Observatory. With it
absent or `stage="off"`, the 120-cycle parity fingerprint is unchanged
(`d563c22e8301725a`). Live use needs the cyber stream's contexts to expose
an observable signature, which the current procedural stream does not.
After that, a small opt-in hook in the Engine's forest step would call
`observe`, `trainees` and `deploy_choice` and checkpoint
`CompetenceAdapter.snapshot()` as a continuation owner. Given the S3
finding, keep exact-key routing for signatures with evidence when concept
keying has no informative scope. That hook is left for the owners of
`observatory_server.py` and `observatory/persistence.py`.

## Reproduce

```powershell
$env:PYTHONPATH = "src;demo"
.venv\Scripts\python.exe demo/discovery_competence.py --seeds engineering --out results/dc126/engineering.json
.venv\Scripts\python.exe demo/discovery_competence.py --seeds evaluation --out results/dc126/evaluation.json
.venv\Scripts\python.exe -m unittest tests.test_competence_adapter
```

Reports refuse to overwrite an existing file.
