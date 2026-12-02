# 104 Source notes: "Plato's Key" (Hazy Research, 2026-11-25)

Status: source notes, 2026-12-02. External reading, not BrainOS evidence.
Application and fixture: [105](105-platos-key-application.md).
Final BrainOS findings: [106](106-platos-key-final-report.md).

Source: Vivien Cheng, Jerry Liu, Morris Yau, Chris Ré, *Plato's Key*,
Hazy Research blog, 25 Nov 2026,
<https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key>.
No paper or code repository is linked from the post.

These notes are a complete section-by-section paraphrase, not a copy.
The article is someone else's copyrighted text, so it is not mirrored
into this repo; read the original at the URL for exact wording. Every
number below is as the post reports it.

## Question and one-line answer

Can one LLM use another LLM's internal representation without any
gradient training? Yes: a rotation plus one global scale, fit in closed
form, lets a recipient model read a donor model's hidden state. Tested
on factual recall across 12 base LLMs from eight families (1.5B-27B).

Running example: the recipient completes "The capital of Germany is"
with "Berlin". Replace its hidden state at "Germany" with the donor's
hidden state at "France", rotated and scaled into the recipient's
space, and the recipient now says "Paris". Three steps: **extract** the
donor state, **map** it, **swap** it in.

Headline results:

1. Rotations transfer factual representations: median 41% transfer
   accuracy, against 55% for swapping within the same model.
2. Rotations chain and survive compression: a chain A→B→C keeps a
   median 99% of the direct A→C accuracy; keeping 256 principal
   components keeps a median 74%.
3. Rotations unlock "dark memories": 18% of facts the recipient stores
   but fails to recall are recovered.

## 1. Rotations transfer factual representations

Framing: factual recall as key-value lookup. Early-to-middle layers
build a **key** at the last subject token; later layers (MLPs) retrieve
the **value** from the weights. The method swaps only the key.

The map, fit on fewer than 5,000 training facts that both models recall:

```
z_B_hat = mu_B + s * R (z_A - mu_A)
R = U V^T,  where  Zc_B Zc_A^T = U S V^T        (thin SVD; orthogonal Procrustes)
s = one global scale from the Frobenius norms of the centered key matrices
```

`mu_A`, `mu_B` are mean keys; `Zc_A`, `Zc_B` are centered key matrices
with one key per column. "Rotation" here includes reflections, and
semi-orthogonal maps when hidden widths differ.

Setup: 20 model pairs, 8,800 facts, 16 relations. Transfer accuracy is
the share of swaps after which the recipient outputs the donor's
answer. Train/validation/test split by subject; swap layers chosen on
validation.

Results:

- Rotation median 41% (range 34-46%); self-swap median 55%; rotation
  keeps a median 73% of self-swap (range 60-93%).
- Cross-family pairs (75% of self-swap) do no worse than within-family
  pairs (69%).
- Controls: random rotations and shuffled-pair rotations (shown in the
  figure as near-floor).
- Alternatives rarely win: ridge without rescaling, whitened rotation
  (vecmap) and a trained MLP significantly beat the rotation in only 7%
  of comparisons (Holm-corrected p < 0.05). Rescaled ridge is
  competitive; a least-squares scale never significantly helps.
  Wasserstein Procrustes, which needs no paired facts, reaches a median
  87% of rotation accuracy.
- **Geometric similarity is not functional transfer.** Choosing layers
  by mutual k-NN similarity (mKNN, the Platonic Representation
  Hypothesis metric) gives median 4.5% transfer, about a tenth of
  transfer-selected layers. mKNN peaks in the first 5% of depth;
  transfer peaks at 22-38% of depth.

## 2. Rotations chain and work in lower dimensions

Question: do all the models share one geometry? Two tests.

- **Chaining.** Compose A→B and B→C maps (no direct A→C map, B never
  run). Of 47 chains, 40 keep at least 95% of direct accuracy; none
  falls below 92%; median 99%.
- **Compression.** Reduce each model's width (1,536-5,120) to its top
  principal components; set the recipient's remaining components to the
  training mean. Median accuracy relative to the full rotation: 4% (16
  components), 13% (32), 35% (64), 57% (128), 74% (256), 87% (512), 90%
  (1,024). Gains flatten past 256.

Reading: consistent with each model being a rotated view of one shared
lower-dimensional space, so each model may need only **one** rotation
into a shared space (illustrated by aligning all 12 models jointly,
each with its own rotation and scale).

## 3. Rotations unlock dark memories

"Dark memories" (prior work, arXiv 2503.15299): facts a model stores
but fails to recall. Example: with its own key for "Interstellar" the
recipient names Denis Villeneuve as director; with the donor's rotated
key it names Christopher Nolan.

Of 2,600 misses (donor recalls, recipient does not), 1,463 (56%)
qualify as dark by any of three checks: correct with three in-context
examples; correct under a paraphrase; or the correct answer ranks first
among up to 50 answers for that relation. Rotated donor keys, with no
weight updates, recover 267 of them (18%). No control recovers more
than 1.1%.

## Looking ahead (authors)

The authors read this as functional evidence for the Platonic
Representation Hypothesis (representations are partly interchangeable)
and connect it to their view of MLPs as Hebbian memories. Directions
named: shared geometry beyond single facts (multi-hop reasoning,
post-trained and larger models, other modalities) and efficient systems
(porting knowledge across models, reusing hidden states, latent
communication between models).

## References cited by the post

- Platonic Representation Hypothesis, mKNN: arXiv 2405.07987
- Similarity of representations: arXiv 1905.00414
- FFN layers as key-value memories: arXiv 2012.14913
- Locating facts (keys): arXiv 2202.05262
- Attribute extraction (values): arXiv 2304.14767
- Linear maps between spaces (ridge): arXiv 1309.4168
- Trained MLP maps: arXiv 2503.04429
- Wasserstein Procrustes: arXiv 1805.11222
- Dark memories: arXiv 2503.15299
- Whitened rotation (vecmap): github.com/artetxem/vecmap
- Orthogonal Procrustes: en.wikipedia.org/wiki/Orthogonal_Procrustes_problem
- Lab context: hazyresearch.stanford.edu/blog/2026-07-22-mlps-are-hebbians

## Caveats for anyone reusing it

- A blog post, not a peer-reviewed paper; no released code to rerun.
- Base models only, single-hop factual recall only.
- 41% median transfer is well below self-swap; it is a working channel,
  not a lossless one.
- The scale formula is described as one global scale from Frobenius
  norms; for `z_B_hat = mu_B + s R (z_A - mu_A)` to match the
  recipient's spread, `s = ||Zc_B||_F / ||Zc_A||_F`. The BrainOS port
  uses that direction (doc 105).
