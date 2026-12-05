# 105 Plato's Key for BrainOS: latent key exchange between cells

Status: engineering design + engineering fixture, 2026-12-02. Not
preregistered, not evidence. Source notes: [104](104-platos-key-source-notes.md).
Continues the Communication Rev2 line ([101](101-communication-rev2-audit-and-review.md)-[103](103-evidence-communication-freshness-directory-live.md)).
Consolidated findings: [106 final engineering report](106-platos-key-final-report.md).

## Why it matters here

Current research framing: [152 DRCF](152-developmental-reentrant-cognitive-field.md)
places Plato's Key within contextual representational interoperability. The hub
proposal below is a historical engineering option, not a universal latent space
or system mind. Recipient-specific recurrent reasoning and persistent collective
contexts require separate implementation and qualification. Results in docs
106 and 136-138 retain their original scope.

Rev2 Section 04 lists a `representational` message family and Section
07 "latent encoder/decoder versioning"; doc 101 deferred both behind
G1-G4, and doc 103 has now passed G1-G6 for symbolic messages. The
open question for the representational channel was *how two cells with
private, differently sized hidden spaces could read each other at all*
without a jointly trained encoder (which would couple their training
and break cell autonomy).

Plato's Key gives a candidate answer that fits BrainOS doctrine:

| BrainOS need | What the article offers | Fit |
| --- | --- | --- |
| Cells stay autonomous; no shared gradient | Closed-form map (one SVD), no training of either party | Strong |
| Everything is priced in flops | Fit cost is one `d x d` SVD on paired keys; apply is one matvec | Strong: cheap and declarable |
| Lineage/provenance on every message (G3) | Alignment depends on fit data and configuration | Rounded fit-data digest is a starting point; complete map identity and cell versions still needed |
| O(N^2) pairwise relationships do not scale | Chains compose; one map per cell into a shared hub | Hub turns N^2 maps into N |
| "Who sees what" is the binding constraint (doc 17) | A donor key carries what the donor saw | Key exchange is exactly masked-view exchange (E3 follow-up) |
| Stored-but-unreachable knowledge | Dark-memory recovery | Sensory rescue: a cell with a bad view borrows a peer's key |
| Measure function, not similarity (house rule) | mKNN does not predict transfer | Reinforces: gate on transfer, never on geometry |
| Inheritance across different widths (docs 68/69, 84/85) | Semi-orthogonal maps between widths | A daughter or successor of a new width can read its ancestor |

## Where it plugs in

1. **Representational channel of the Exchange.** A `representational`
   message carries a mapped key plus the map's `record()` (kind, src,
   dst, widths, scale, `fit_digest`, `fit_flops`). The fit is one
   governed operation charged at `fit_flops`; each send is charged
   `apply_flops` on top of the Exchange's byte cost. The receiver's
   readout of the key is its own act; delivery still means receipt only.
   This is proposed wiring: current maps are mutable and `fit_digest`
   hashes fit keys rounded to nine decimals plus the fit kind. It does
   not bind the full matrix, all configuration or either cell version.
2. **Directory (G5).** The expertise directory already learns *whom* to
   ask; a latent channel adds *how* to ask when the expert's answer
   schema differs from the asker's (cross-task arm below).
3. **Fission and inheritance.** After division, daughters' hidden spaces
   drift apart; a map fit on the parent's anchor inputs keeps them
   mutually readable. A successor of a different width can read an
   ancestor's keys (semi-orthogonal map).
4. **Hub = shared latent space.** `fit_hub` gives each cell one map in
   and out of a common space: the natural substrate for broadcast and
   for the Observatory to show "what the population thinks about s".
5. **Freshness (doc 103).** A map is a claim about two cells' current
   geometry. It goes stale when either cell trains. Rule: a map is
   valid for the pair of cell *versions* it was fit on; any promotion of
   either net invalidates it, and the verification-probe idea from doc
   103 applies (re-check transfer on a few anchors before reuse).

What it does **not** give: a reason to prefer keys over answers. When
the donor can answer the recipient's question in the recipient's terms,
sending the answer is cheaper. Keys pay only when the donor *cannot*
answer (different task, cross-task arm) or the recipient *cannot see*
(sensory rescue arm).

## Implementation

- `src/brainos/ecology/latent.py` (stdlib only; imports only
  `kernel.contracts.digest`, so it is kernel-free math and standalone):
  one-sided Jacobi `svd`, `fit_rotation` (Procrustes + one global
  scale, reflections and unequal widths allowed), `fit_ridge` (rival,
  optional rescale), `random_rotation` (control), `compose` (chains),
  `pca` / `compress` (top-k transfer), `fit_hub` (generalized
  Procrustes into a shared k-dim space), `mknn` (PRH geometry, reported
  beside transfer, never instead), `orthogonality_error`. Maps are
  `LatentMap` records with `fit_digest`, `fit_flops`, `apply_flops`.
- `demo/platos_key_fixture.py`: the article's protocol on TinyNet cells.
- `tests/test_latent.py`: exact recovery of known rotation/scale/shift,
  reflections, unequal widths both ways, composition identity, ridge
  recovery, hub round trip, mKNN invariance, digest determinism, the
  kernel-free import rule, and a directional fixture smoke test.
- `tests/test_latent_properties.py`: generated rectangular and
  rank-deficient matrix checks for reconstruction, energy preservation,
  orthogonality and input ownership.

No change to the Exchange, the live organism or the Observatory. Wiring
the representational family is gated (below).

## Fixture design (TinyNet port)

World: subjects with a hidden 4-d attribute vector, observed through one
shared 12-d linear sensor with noise. Relation r maps attributes to a
value, quantized to 4 levels (chance 0.25). A cell is a `TinyNet`
trained on one relation; its **key** is the hidden activation, its
**value lookup** is its own linear readout. Population: four cells on
relation 0 with widths 10/14/18/24 and different seeds, plus one
relation-1 cell of width 16. Maps are fit on train-subject keys only;
**no labels are needed to fit** (only shared observations). Accuracy is
on held-out subjects (split by subject, as in the article).

Arms per ordered pair (12 pairs per seed): rotation, rescaled ridge,
random rotation, shuffled-pair rotation, recipient's mean key, and
self (recipient's own key). Extra tests: chains (24 per seed), top-k
compression, hub transfer, dark-memory rescue (recipient's sensor gets
noise sd 1.0 on test subjects; misses it answers correctly on a clean
view are "dark"), and cross-task (donor on relation 0, recipient on
relation 1).

The compression probe truncates keys around an already fitted
full-width map; the article fits its map after reducing dimensions.
This port is a BrainOS engineering analogy, not an exact replication.

Engineering seeds 800-807, never used before; nothing tuned on them
after the first full run.

## Engineering results

Completed run: seeds **800-807**, 150 subjects per seed (100 train,
50 held out), 300 training epochs, four same-task cells plus one
cross-task cell. Raw per-seed results and summary:
[`results/platos-key/engineering.json`](../../results/platos-key/engineering.json).
Recomputing `summarize(runs)` from the saved rows reproduces its summary
exactly. Results are descriptive engineering measurements; the 96 pairs
share cells and subjects within eight seeds and are not 96 independent
replicates. No paired confidence interval has been computed.

| Same-task arm (96 ordered pairs) | Median held-out accuracy |
| --- | ---: |
| Recipient's own key | 0.83 |
| Rotation + global scale | 0.75 |
| Rescaled ridge | 0.84 |
| Random rotation | 0.28 |
| Shuffled pairing | 0.20 |
| Recipient mean key | 0.26 |

The median per-pair rotation/self ratio is **0.895**. Rotation beats
shuffled pairing and mean-key on 96/96 pairs, but random on **93/96**
(one tie, two losses). Exceptions: seed 802 c2->c1, 0.74 vs 0.80;
seed 803 c3->c2, 0.64 vs 0.64; seed 807 c2->c1, 0.72 vs 0.76.
Rescaled ridge beats rotation on **71/96** pairs (three ties).
This fixture supports testing aligned keys, but does not establish a
special advantage of orthogonal maps over a general linear map.

| Additional arm | Engineering result |
| --- | --- |
| Compression | Median accuracy/direct-rotation ratio: 0.582 at k=2; 1.000 at k=4, 6 and 8 |
| Chains (192 triples) | Median chain/direct ratio 1.000; 83.9% retain at least 95% of direct accuracy; minimum ratio 0.816 |
| Hub (96 pairs, k=10) | Median hub/direct ratio 1.000; 93/96 retain at least 90%; minimum ratio 0.861 |
| Sensory rescue | 1,919 clean-correct/noisy-wrong cases among 2,035 donor-correct recipient misses; aligned keys recover 1,538/1,919 (80.1%), random keys 649/1,919 (33.8%) |
| Cross-task (32 pairs) | Median accuracy: self 0.85, aligned key 0.72, random key 0.25, donor's relation-0 answer scored against relation 1: 0.29; aligned beats random 32/32 |
| Geometry | Median train-anchor mKNN 0.671; this is not a transfer gate |
| Declared cost | Median fit 114,408 FLOPs; per-key apply 544 FLOPs; per-cell training 7,110,000 FLOPs |

The compression result is consistent with the constructed world's four
latent attributes; it does not establish compression on richer tasks.
Hub results describe four cells, not a population-size scaling study.
Costs are the implementation's declared arithmetic estimates, not
measured execution cost or governed charges.

**Keys versus answers remains untested at equal cost.** Sensory rescue
only counts cases where the donor already knows the answer, so sending
that answer would solve every counted case. The cross-task answer arm
scores the donor's different-task output, rather than teaching it the
recipient's task under a matched budget. Neither arm passes K2.

K1-K3 remain open: these are spent engineering seeds, the every-pair
random-control criterion is not met, and a median hub ratio of 1.000
does not imply every pair retains 90%. K4-K6 were not exercised. No
fixture parameters or learning rules were tuned after recovering these
results. The later math refactor below preserves their outputs.

### Reproduction and verification

From the repository root:

```powershell
.venv\Scripts\python.exe demo\platos_key_fixture.py --seeds 8 --first-seed 800 --subjects 150 --epochs 300 --out results/platos-key/reproduction.json
.venv\Scripts\python.exe -m unittest discover -s tests -p test_latent.py -v
```

The original full run completed with exit code 0 in the recovered Claude
session. On resumption (2026-12-02), the existing saved artifact was
checked and all **15 tests passed**, including the directional fixture
and deterministic repeat. The original saved JSON is ignored by Git
under the repository's results policy;
the command above regenerates it at a separate path.

Before refactoring, the full eight-seed command was rerun to
`results/platos-key/refactor/reproduction-before-refactor.json`.
Both `runs` and `summary` exactly match the original artifact (the
output path in `config` differs). This establishes reproducibility of
the engineering run; it does not close the fresh-seed gates.

SHA-256 recorded at recovery (these identify the recovered files, not a
source manifest recorded by the original run):

```text
engineering.json       50ab4e5c38ba08be6973d6b1548d760d6c444f86c24e03d2a2c11a13a8e3093f
ecology/latent.py      0a94427913ebc33946db6a78fbfcd1a09b75fc7652ca1d1d8df64719b2064f91
platos_key_fixture.py  a1d0bdad42dac150e085527b647a217fde5d086b4c2c10fde11d38db2806beb5
test_latent.py         5301fb4f53ad51e3df9f28d53dfb7db9b224bc3e3bcd673dd4e48bd8c51db730
```

### Measured implementation refactor

The original module was copied to
`results/platos-key/refactor/latent_baseline.py` before editing. A
`cProfile` run of the existing latent tests attributed 5.89 of 9.74
seconds to SVD (inclusive, instrumented time). Jacobi's inner loop
repeatedly indexed columns of a row-oriented matrix. SVD now stores
columns directly during the rotations and converts back at its public
boundary. Summation order, rotation order, public API and declared
FLOP formulas are unchanged. The fixture file remains byte-identical.

Four alternating baseline/candidate process pairs, including a final
confirmation pair, measured the same matrix batch and small fixture
(seed 801, 60 subjects, 80 epochs, k=2/8). No profiling was active in
these timed runs. Median elapsed times on this Windows/Python 3.12
development host:

| Workload | Original | Refactored | Time reduction |
| --- | ---: | ---: | ---: |
| Ten SVD inputs, including rectangular, zero and rank-deficient matrices | 0.478 s | 0.354 s | 25.9% |
| One complete small fixture seed | 2.022 s | 1.764 s | 12.8% |

Every process produced identical hashes for the full SVD outputs and
fixture results (including declared costs). The confirmation pair's
fixture times were 2.005 s and 1.770 s. This is a local improvement,
not an estimate for a live organism or a different machine; four pairs
do not characterize tail latency. Raw observations, the comparison
script and environment record are in
[`results/platos-key/refactor/`](../../results/platos-key/refactor/).
The script can be rerun with
`.venv\Scripts\python.exe results/platos-key/refactor/compare.py` while
the saved baseline is present. These local artifacts follow the same
Git-ignore policy as the engineering result.

The new property test checks 80 generated small matrices plus explicit
zero and rank-deficient examples against reconstruction, Frobenius
energy, orthogonality and input-ownership invariants. It supplements
the 15 existing latent tests; it does not replace the transfer gates.

After refactoring, a second full run to
`results/platos-key/refactor/reproduction-after-refactor.json` again
matched every original per-seed row and the summary exactly, including
declared FLOP costs. Candidate module SHA-256:
`ec4b4fb9f777f866a91fc3d00eee04980aaccc64c343904efda8fd0849b46141`.

## Gates before this becomes a claim

| Gate | Question | Pass rule (to preregister) |
| --- | --- | --- |
| K0 | Math correct | `tests/test_latent.py` green (done) |
| K1 | Transfer beats controls on fresh seeds | rotation > random, shuffled, mean-key on every pair; paired CI |
| K2 | Keys beat answers where answers cannot exist | cross-task and sensory-rescue arms beat "ask for the answer" at equal flops |
| K3 | Hub scales | hub transfer >= 0.9x direct with N maps instead of N(N-1) |
| K4 | Staleness handled | after either cell trains, a stale map is detected by an anchor probe before damage (doc 103 drift fixture) |
| K5 | Governed wiring | `representational` messages through the Exchange, charged fit + apply, map digest in lineage; G1-G3 tests still green |
| K6 | Live, read-only | Observatory shows hub-space positions; no change to training |

Seeds for K1-K3 must be fresh (not 800-807) with thresholds written
down first, per the house rule.

## Open questions

- TinyNet's readout is linear, so a "value lookup" here is one
  direction; the article's MLP retrieval is far richer. A multi-output
  or two-layer cell is the honest next step before any claim about
  "dark memories" in BrainOS.
- Anchor choice: which shared observations should two cells fit on, and
  how many? The article used fewer than 5,000; the fixture uses ~100.
- Wasserstein Procrustes (no paired anchors) would let cells that have
  never seen the same input align; not implemented.
