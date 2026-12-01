# 88 — Adaptive spiral primitive: mathematical design and plan

**Kind:** Design + plan (Track G, Phase 0). Not a prereg. The frozen
protocol is a later doc, written after pilots set budgets (Phase 5).
**Reference:** `tests/learned_primitive_test.py` (kept unchanged as the
regression oracle; numpy/scipy, all six checks PASS on 2026-12-01).
**Code:** framework primitive `src/spiral/cell.py`; benchmark application `demo/spiral_bench/` (PyTorch, optional dependency; the BrainOS kernel
stays stdlib-only and never imports it).

## Question

Do learned norm-preserving directional dynamics, combined with nonlinear
radial and excitation feedback, make a useful recurrent computational
primitive, beyond being an interesting bounded dynamical system? Negative
results count.

## 1. The continuous system

State z ∈ ℝⁿ, excitation ρ ∈ [0,1), input x ∈ ℝᵈ.

    R = ‖z‖₂,  d = 1 − ρ + R,  q = c·g/d,  P = qR
    ż = (q − δ) z + Ω z,           Ω = (A − Aᵀ)/2
    ρ̇ = α P (1 − ρᵐ) − λ ρ
    g = g_θ(z, ρ, x) ∈ [0,1],  A = A_θ(z, ρ, x),  c, α, λ, δ > 0,  m ≥ 1

### Guarantees (proved; checked numerically by the reference)

| | Statement | Why |
| --- | --- | --- |
| C1 | Ṙ = P − δR for any learned g, Ω | zᵀΩz = 0, so d‖z‖²/dt = 2(q − δ)R² |
| C2 | ρ ∈ [0,1) is forward-invariant | ρ̇ ≥ 0 at ρ = 0; ρ̇ = −λ at ρ = 1 since 1 − 1ᵐ = 0 |
| C3 | R(t) ≤ max(R₀, c/δ) | q ≤ c/R when ρ < 1, so Ṙ < 0 once R > c/δ |
| C4 | R(t) ≥ R₀e^(−δt) | q ≥ 0 |
| C5 | z = 0 is invariant (absorbing) | ż = 0 at z = 0, and then P = 0 and ρ decays |
| C6 | If g ignores direction, (R, ρ) is closed and Ω cannot affect R or ρ | C1 and C2 involve only R, ρ, g |

C6 matters for the hypotheses: rotation can only affect what is computed
through a direction-aware g, a direction-aware decoder, or Ω-dependent
inputs. A rotation that the readout cannot see is cosmetic.

## 2. The discrete cell (the actual primitive)

One step of size h, with g, Ω, q evaluated at the start of the step:

    C   = (I − hΩ/2)⁻¹(I + hΩ/2)                     (Cayley; computed by linear solve)
    z'  = (1 + h q) / (1 + h δ) · C z                 (linearly implicit radial factor)
    k   = α c g R / d · s_m(ρ),  s_m = 1 + ρ + … + ρ^(m−1)
    ρ*  = k / (k + λ),  ρ' = ρ* + (ρ − ρ*) e^(−(k+λ)h) (exact for frozen k)

Since (1 − ρ)s_m(ρ) = 1 − ρᵐ, the ρ equation is ρ̇ = k(1 − ρ) − λρ, which is
linear in ρ for frozen k. That is why the exponential update is exact
over a step.

### Discrete guarantees (hold for every h > 0)

| | Statement | Why |
| --- | --- | --- |
| D1 | CᵀC = I | I ± hΩ/2 commute and I − hΩ/2 is always invertible (eigenvalues 1 ∓ iθ) |
| D2 | R' − R = h(P − δR)/(1 + hδ) | the discrete radial identity; → C1 as h → 0 |
| D3 | ρ' ∈ [0,1) | convex combination of ρ and ρ* < 1 |
| D4 | R' ≤ (R + hc)/(1 + hδ), so R_k ≤ max(R₀, c/δ) | qR ≤ c |
| D5 | z = 0 is a fixed point | factor times 0 |
| D6 | fixed points of the step equal the ODE equilibria | z' = z iff q = δ (or z = 0) and ρ' = ρ iff ρ = ρ* |

## 3. Unresolved issues (to fix or measure, not to hide)

- **U1 Bounded state does not mean bounded gradients.** ∂z'/∂z contains
  (1 + hq)/(1 + hδ) with q = cg/(1 − ρ + R). When R → 0 and ρ → 1, q
  ≈ c/(1 − ρ) can be very large, so the Jacobian can explode while the
  state stays bounded. *Plan:* measure gradient norms separately from
  state norms (H1 covers only state). Ablate a floor d ≥ 1 − ρ_max + R
  with ρ capped at ρ_max < 1 if U1 shows up in practice.
- **U2 Absorbing zero (C5).** Input modulates g and Ω but cannot start a
  zero state. Two variants, kept separate:
  - **V-init:** learned z₀ ≠ 0 (parameterized with ‖z₀‖ ≥ r_min) plus input-conditioned g, Ω.
  - **V-inject:** ż = (q − δ)z + Ωz + b(x), with ‖b‖ ≤ β (b = β·v/max(1, ‖v‖), v = W x).
    Modified guarantees: Ṙ = P − δR + ⟨ẑ, b⟩ (C1 becomes an equality with
    a bounded extra term), R ≤ max(R₀, (c + β)/δ), and z = 0 is no longer
    absorbing. Discrete: (1 + hδ) z' = (1 + hq)Cz + h b, so R' ≤ (R + h(c + β))/(1 + hδ).
    These are tested separately (T-inject).
- **U3 Direction-aware g needs ẑ = z/R**, which is not smooth at 0. Use
  z/√(R² + ε²) inside g, and use smoothed R for autograd.
- **U4 Cayley compresses rotation at large h.** Its angle is 2·arctan(hω/2) ≤ π,
  so large steps keep norms but slow rotation. "Bounded at large h" is
  therefore not the same as "task dynamics preserved at large h". This is
  measured by task accuracy against h, not by bounds.
- **U5 m.** For constant gain, the tipping point is set by c·g/δ, not m
  (one ring for every m when c·g/δ ≥ 1; a fold already at m = 1 when it
  is < 1). With learned, state-dependent g this is not proved, so m stays
  configurable and is an ablation (m = 1 default, m ∈ {4, 16}).
- **U6 Explicit-in-Ω step.** Ω is frozen at the step start. Orthogonality
  (D1) is exact regardless; accuracy is first order (measured).
- **U7 Low-rank Ω = UVᵀ − VUᵀ.** Write W = [U V] ∈ ℝ^(n×2r), J = [[0, I], [−I, 0]],
  so Ω = W J Wᵀ. With a = h/2 and J⁻¹ = −J, Woodbury gives
  (I − aΩ)⁻¹ = I − W(J/a + WᵀW)⁻¹Wᵀ. So Cz = y − W·solve(J/a + WᵀW, Wᵀy)
  with y = z + aWJWᵀz: one 2r × 2r solve per example, cost O(n·r² + r³)
  instead of O(n³). The low-rank variant is verified against the
  dense reference (same U, V): 8e-14 in float64; in float32 the gap
  tracks cond(I − hΩ/2) (3.9e-5 at h = 20, cond 5.3e2), i.e. rounding.
- **U8 Precision.** In bf16, ρ = 0.999 rounds to exactly 1.0, which
  breaks ρ < 1. ρ is therefore always stored in float32, and the step
  runs in float32 for half-precision states.

## 4. Architecture

    x_t → encoder (shared across all models) → core → decoder (shared)
                                                └→ optional halting head

- Core variants: spiral-dense, spiral-lowrank, each with V-init or V-inject.
- Positive physical constants by softplus; g by sigmoid; z₀ learned.
- Readout uses [z, ρ, R] so direction and excitation are both visible.
- Halting: PonderNet-style per-step halting probability with a
  geometric prior, or ACT; the same head for every core.
- Compute is measured as executed steps, FLOPs (counted per op
  analytically and cross-checked with torch.profiler), wall-clock latency
  (CUDA events, warmed up) and peak memory (torch.cuda.max_memory_allocated),
  never as activation size.

## 5. Baselines and fairness

Vanilla tanh RNN, GRU, LSTM, antisymmetric RNN (Chang et al. 2019),
an orthogonal RNN (Cayley-parameterized recurrent matrix), GRU + the same
halting head, and a **bounded-gain control**: the same gated update
z' = (1 + hq)/(1 + hδ)·M z with an unconstrained learned M and no ρ. That
control separates "the spiral geometry helps" from "a bounded gain
helps".

- Two matchings per comparison: parameters (±10%) and compute per step
  (FLOPs ±10%), by adjusting hidden size.
- Same encoder/decoder, data, optimizer family, epochs, and an equal
  hyperparameter search budget (the same number of random-search trials
  per model, the same search space shape).
- Selection on validation only; test sets touched once, at the end.

## 6. Benchmarks

- **A Associative recall:** K key–value pairs, distractors, a query
  after a delay. Train at length ≤ L, test at 2L and 4L.
- **B Selective delayed memory:** relevant symbols marked by update
  cues, distractors, then recall. Delay and distractor rate varied
  independently.
- **C Variable-depth pointer chasing (primary):** a random function
  f: [N] → [N] with randomized node identities each example. The table
  is supplied at every computation step as the input (identical for all
  models), with the start node and the hop count k. Train on k ∈ 1–8,
  test on 9–16 and 17–32. Graph instances are generated per seed and
  split by a hash of the table, so no test table appears in training.
  Settings: fixed depth (T = k_max steps for every model) and adaptive
  depth (halting head, task loss + τ·expected steps, τ swept to trace
  Pareto curves). ρ interventions: freeze at its step-0 value, shuffle
  across the batch, replace with a constant.
  **Correction from Phase 3 smoke (before any pilot or prereg):** with
  uniformly random functions on 8 nodes, f^k collapses onto short
  cycles. The hop-free heuristic "the start's eventual cycle node"
  scored 0.59–0.66 on the deepest band, above every trained model, so
  the task measured cycle collapse, not depth. Tables are now a single
  random cycle on N = 10 nodes (random order per example). Every hop
  moves to a new node, and all hop-free heuristics checked score ≤
  0.125 (chance 0.10). Fixed-depth inputs carry a per-step hop flag
  (1 on the first k of 32 steps), so the model must hop when flagged and
  hold afterwards, without also learning to count. The adaptive setting
  keeps k as an input, and the halting head decides when to stop. The
  space of tables is 9! = 362,880. Test tables (12,564 distinct) are
  excluded from training by hash.
- **D sMNIST and psMNIST:** 14×14 average-pooled (196 steps, not
  784) to fit the seed × model budget on one GPU; reported as a
  deviation. Only psMNIST runs in the final comparison (sMNIST is a
  weaker test of long-range memory). pixel-by-pixel, 784 steps; the permutation
  is fixed and recorded. These are established datasets and are
  reported separately from the synthetic ones.

## 7. Hypotheses (stated now; frozen with thresholds in the Phase 5 prereg)

- **H1 (engineering):** the cell keeps R ≤ max(R₀, c/δ) and ρ ∈ [0,1)
  over 10⁴-step rollouts at h up to 20 (state). Gradient norms are
  reported separately and are not part of H1.
- **H2:** learned rotation beats matched non-rotational controls (no
  rotation; fixed orthogonal rotation) on A, B or C.
- **H3:** excitation feedback improves the accuracy–compute Pareto front
  relative to GRU + halting on C.
- **H4:** without difficulty supervision, executed steps increase with
  k on C, and ρ interventions change accuracy (causal, not only
  correlational).
- **H5:** better length or depth extrapolation (A at 4L, C at 17–32)
  than the best matched baseline.

Success requires beating a strong baseline (GRU, LSTM or orthogonal
RNN), supported by ablations, with 5 seeds and 95% bootstrap intervals.

## 8. Ablations

No ρ feedback; fixed ρ; no rotation; fixed orthogonal rotation;
unconstrained recurrent M; direction-independent g; constant g; m = 1
vs 4 vs 16; dense vs low-rank; fixed vs adaptive depth; plus the
bounded-gain control above.

## 9. Phases and gates

| Phase | Output | Gate to continue |
| --- | --- | --- |
| 0 | this doc | review of claims in the reference: done, all hold |
| 1 | `src/spiral/cell.py`, `tests/test_spiral_cell.py` | D1–D6, U2 bounds, U7 parity, batching, grads, fp16/bf16 all green on CPU and CUDA |
| 2 | baselines, generators, runner, manifests | every model and task runs end to end on CPU in < 1 min |
| 3 | smoke | every architecture beats chance on every task |
| 4 | pilots | budgets set; search space fixed |
| 5 | frozen prereg (doc 89+) | thresholds, seeds, test sets sealed |
| 6 | final runs, evidence doc, dashboard | — |

Seeds: development/pilot seeds 0–99; final seeds 500–504 (sealed until
Phase 5). Results under `results/spiral/` (untracked, per .gitignore).
