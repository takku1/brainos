# 136 Emergent shared layer: is the Plato's-key hub an implicit "main mind"?

Date: 2026-12-03. Status: **exploratory test of an owner hypothesis**.
Not a claim about consciousness; it tests the functional, measurable part.

## Hypothesis (owner, informal)

Later framing: [152 DRCF](152-developmental-reentrant-cognitive-field.md) studies
recurrent, contextual collective state without requiring an averaged hub or
permanent main mind. It does not overturn the negative results below or qualify
a replacement. This report preserves the original hypothesis and experiment.

The "harmonic layer" of the earlier Mizuki designs and the Plato's-key hub
in BrainOS may be the same kind of thing: a shared representation that is
not stored explicitly in any cell's data but emerges from all the cells'
activity, and acts as the system's integrated "main" state.

Related prior work in this drive:
- Mizuki `docs/whitepapers/Global-Workspace.md`: conscious access defined
  functionally as global availability after ignition (Dehaene & Changeux).
- `harmonic_resonance`: one Stuart-Landau oscillator field where coherent
  patterns emerge from coupling.
- BrainOS docs 104-106 and `ecology/latent.py`: closed-form maps between
  cells' private hidden spaces and a generalized-Procrustes hub.
- External: Platonic Representation Hypothesis (Huh et al., 2024):
  independently trained models converge toward a shared statistical model
  of the world. Global Workspace Theory (Baars; Dehaene). Integrated
  information (Tononi) and causal emergence (Rosas et al., 2020): an
  emergent macro-variable should carry information its parts do not.

## Operational form

A population of TinyNet cells observes one hidden world (4 latent
attributes). Each cell sees only 3 of 12 sensor channels, fewer than the
4 attributes, so no single cell can recover the world on its own, and each
is trained on a different relation (task). The "shared layer" is the hub
from `latent.fit_hub` (k = 4) fit on the cells' paired hidden keys; its
state for a subject is the mean of the cells' mapped keys. It exists only
as a fitted map plus a consensus. Nothing in any cell stores it.

## Predictions (fixed before the run)

Held-out subjects; seeds 900-909 (never used before); linear ridge
decoders fit on training subjects only.

- **P1 Integration.** The hub decodes the full latent attribute vector
  better (R^2) than the best single cell. Fails if hub <= best cell.
- **P2 More than compression.** At matched dimension k = 4 the hub decodes
  the latent world at least as well as plain PCA of all cells' concatenated
  keys. Fails if PCA-concat beats hub on the majority of seeds; then the
  "layer" is just pooled data, not a consensus structure.
- **P3 Emergence from learning.** Trained cells' hub beats the hub of the
  same cells untrained (same inputs, random weights). Fails if untrained
  >= trained: then the shared structure comes from the shared world and
  sensors, not from activity or learning.
- **P4 Population.** Hub decoding improves as cells join (n = 1..5).
- **P5 Novel question.** A readout trained on the hub answers a relation
  no cell was trained on better than the best single cell's key.
- **Control.** A hub fit on shuffled pairings must fall to near zero R^2.
- **Coherence (the "harmonic" measure).** C = 1 - (mean within-subject
  spread of the cells' hub images) / (total spread), on held-out subjects:
  1 means every cell lands on the same hub point, 0 means no agreement.
  It is the representational analogue of an oscillator order parameter.
  Predicted: trained > untrained, and shuffled pairing near 0. Because a
  linear decoder can read any linear mixture of the cells, the shuffled
  R^2 alone cannot show that a consensus exists; coherence can.

Paired per-seed differences are reported with a bootstrap 95% interval.
The hypothesis survives in its functional form only if P1, P3, P5 and the
control hold. P2 decides whether "consensus" adds anything beyond pooling.

## Results

Run: `py demo/emergent_hub_fixture.py --seeds 900-909 --out results/emergent-hub/run.json`
(10 seeds, 300 epochs, 5 cells; one smoke run on seed 1 at 30 epochs before
it, not counted). Paired differences: mean [95% bootstrap interval].

| Representation (trained cells) | World R^2 | Novel-question R^2 |
| --- | ---: | ---: |
| Best single cell (its full key) | 0.753 | 0.836 |
| Consensus hub, k = 4 | 0.517 | 0.471 |
| PCA of all keys, k = 4 | 0.989 | 0.882 |
| All keys concatenated | 0.991 | 0.886 |
| Same cells untrained: hub / concatenated | 0.466 / 0.991 | 0.443 / - |

| Prediction | Result | Verdict |
| --- | --- | --- |
| P1 hub > best single cell | -0.236 [-0.377, -0.144] | fails |
| P2 hub >= PCA-concat | -0.472 [-0.597, -0.386]; PCA wins 10/10 seeds | fails |
| P3 trained hub > untrained | +0.051 [+0.026, +0.077] world R^2; coherence +0.006 [-0.002, +0.013] | weak pass on R^2, none on coherence |
| P4 improves with population | 0.669, 0.595, 0.570, 0.552, 0.517 for n = 1..5 | fails (reverses) |
| P5 novel question via hub | -0.365 [-0.530, -0.218] | fails |
| Control: shuffled pairing | coherence 0.24 vs 0.78 trained; R^2 -0.04 | passes |

## Interpretation

**The consensus form of the hypothesis is falsified here.** A shared layer
defined as what the cells agree on is real (coherence 0.78 against 0.24
for broken pairings) but it is the poorest representation of the world in
the system, and it gets worse as cells join. Averaging into agreement
discards exactly what each cell contributes that the others lack.

**Integration itself is real, and it lives in the differences.** Reading
all cells together recovers the world almost perfectly (0.99) while no
single cell can (0.75), because each sees only 3 of 12 channels. That
whole-greater-than-parts information is stored in no cell. But it appears
in a reader that keeps the cells' differences, and it needed no learning:
untrained cells give the same 0.99. Here it comes from diverse views of a
shared world, not from activity.

**Coherence comes from the world, not from learning.** Trained and
untrained cells agree equally (0.777 vs 0.771). Training adds a small
amount of world information to the consensus, nothing to the agreement.

This matches integrated-information theories, which require integration
and differentiation together, and it predicts a familiar failure: total
agreement is a loss state, like hypersynchrony (the epileptic regime
`harmonic_resonance` already models).

## Consequence for an oscillation version (doc 137, proposed)

If cells exchange keys gated by phase alignment (communication through
coherence, Fries 2005/2015), this result predicts the best state is
partial, shifting synchrony (metastability near criticality), not maximal
global coherence. A test must compare coupling strengths at matched
compute and measure world information of the group readout, not only
coherence. Phase gating must beat always-on and random gating.

Limits: one synthetic linear-sensor world, TinyNets, linear decoders, ten
engineering seeds. Nothing here bears on consciousness itself.
