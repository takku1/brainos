# 126 Discovery to Forest competence: staged adapter and raw comparison

Date: 2026-12-02. Executes doc 121 "Next executable packages", item 3, on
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

## Results

Pending: added in the commit after the evaluation run.

## Reproduce

```powershell
$env:PYTHONPATH = "src;demo"
.venv\Scripts\python.exe demo/discovery_competence.py --seeds engineering --out results/dc126/engineering.json
.venv\Scripts\python.exe demo/discovery_competence.py --seeds evaluation --out results/dc126/evaluation.json
.venv\Scripts\python.exe -m unittest tests.test_competence_adapter
```

Reports refuse to overwrite an existing file.
