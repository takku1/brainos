# 106 Plato's Key final engineering report

Date: 2026-12-02. Verdict: **standalone mechanism implemented and
reproducible; useful latent exchange in a live BrainOS organism remains
unproved**. Retain the math implementation and the measured SVD
optimization. Keep live integration gated behind a fresh protocol and
matched answer and linear-map baselines.

This closes the initial engineering investigation. It does not certify
the research gates in [105](105-platos-key-application.md). Source notes
are in [104](104-platos-key-source-notes.md); design, detailed results,
commands and recovered-file hashes are in [105](105-platos-key-application.md).

## External finding and BrainOS interpretation

Hazy Research reports that a closed-form rotation and global scale can
transfer hidden factual keys between frozen LLMs: 41% median accuracy
versus 55% self-swap, 99% median retention through chains, 74% retention
with 256 principal components, and 18% recovery of dark memories.
Geometric similarity alone did not select effective transfer layers.
These are the authors' LLM results, not BrainOS results.
[Original article, checked 2026-12-02](https://hazyresearch.stanford.edu/blog/2026-11-25-platos-key).

For BrainOS, the candidate mechanism is a coordinate map between
autonomous cells' private hidden spaces. It could support the Rev2
`representational` message family, inheritance across widths and a
shared hub. Fitting paired keys requires shared observations, but no
joint gradient training. This gives a mechanism to test, rather than a
reason to prefer latent keys over ordinary answers.

## What was built

| Component | Delivered behavior |
| --- | --- |
| [ecology/latent.py](../../src/brainos/ecology/latent.py) | Stdlib SVD, centered Procrustes with scale, ridge rival, random control, affine composition, PCA truncation, hub fitting and mKNN |
| [platos_key_fixture.py](../../demo/platos_key_fixture.py) | Standalone TinyNet transfer, controls, chains, compression, hub, sensory rescue and cross-task probes |
| [test_latent.py](../../tests/test_latent.py) | Fifteen math, provenance, composition, control and deterministic-fixture tests |
| [test_latent_properties.py](../../tests/test_latent_properties.py) | One property test covering 80 generated matrices plus zero and deficient examples |
| Documentation | Source notes, application design, results, reproduction instructions, module/test maps and this report |

No Exchange, live training or Observatory behavior was changed. Fit and
apply costs are declared estimates; no kernel charges were introduced.

## Standalone experiment

Engineering seeds 800-807 each generated 150 synthetic subjects with
four hidden attributes and a shared noisy 12-dimensional linear
sensor. Each seed used 100 training and 50 held-out subjects. Four
relation-0 cells had hidden widths 10, 14, 18 and 24; a relation-1 cell
had width 16. Cells trained for 300 epochs. Alignment used paired
training keys; accuracy used held-out subjects. Four answer classes
give a nominal chance level of 0.25.

The raw artifact is
[`results/platos-key/engineering.json`](../../results/platos-key/engineering.json).
Pairs within a seed share trained cells and test subjects. Counts of
pairs are descriptive and must not be treated as independent samples
for inference. These engineering seeds are spent; there was no
preregistered confirmatory threshold or paired confidence interval.

## Findings

### Transfer works in this fixture and ridge is the stronger rival

| Same-task arm, 96 ordered pairs | Median accuracy |
| --- | ---: |
| Recipient's own key | 0.83 |
| Rotation and global scale | 0.75 |
| Rescaled ridge | 0.84 |
| Random rotation | 0.28 |
| Shuffled pairing | 0.20 |
| Recipient mean key | 0.26 |

Rotation retained a median 89.5% of self accuracy. It beat shuffled and
mean-key controls in all 96 pairs, but random maps in only 93: there
was one tie and two losses. Rotation accuracy ranged from 0.46 to
0.96. Ridge beat rotation in 71 pairs, tied in three and lost in 22.
Keep ridge in future protocols; this experiment does not establish a
special advantage for orthogonal alignment.

### Chaining and a hub usually retain accuracy, with exceptions

Across 192 chains, the median chain/direct accuracy ratio was 1.000;
83.9% retained at least 95% of direct accuracy. The worst ratio was
0.816. Median retention therefore does not imply reliable retention
for every route.

The 10-dimensional hub also had a median ratio of 1.000 across 96
pairs. However, three pairs fell below 90% of direct accuracy; the
minimum was 0.861. Four-cell testing does not demonstrate population
scaling. The implementation returns an inbound and outbound map per
cell, giving O(N) stored maps if callers retain that representation;
materializing every pair's composed map would restore O(N squared)
storage. Consensus fitting and its cost also require measurement.

### Compression tracks the constructed world's small latent dimension

Median compressed/full-rotation accuracy was 0.582 with two principal
components and 1.000 with four, six or eight. A four-attribute synthetic
world makes four-component retention plausible; this is not evidence
for the same compression on richer tasks.

The probe projects keys before and after an existing full-width map.
The article reduces dimensionality and then fits a map. These are
different compression procedures, so the result is an engineering
analogy rather than an exact replication of that experiment.

### Sensory rescue does not establish an advantage over sending answers

Among 2,035 donor-correct recipient misses under degraded sensing,
1,919 were correct under the recipient's clean view. Aligned donor
keys recovered 1,538 of those cases (80.1%); random keys recovered
649 (33.8%). This demonstrates recovery relative to random keys under
an imposed sensor perturbation.

The donor already knows the correct answer in every counted case.
Sending its answer would therefore solve every counted case. The probe
does not demonstrate that a key is better or cheaper than an answer,
nor that TinyNet sensory rescue is the same phenomenon as LLM factual
dark-memory recovery.

### Cross-task transfer is promising but the answer comparison is weak

Across 32 cross-task pairs, median accuracy was 0.72 for aligned keys,
0.25 for random keys and 0.85 for the recipient's own keys. Alignment
beat random on every pair. Scoring the donor's relation-0 answers
against relation-1 labels yielded median 0.29.

The last arm asks a differently trained donor for an output it was not
trained to produce. It does not compare against a donor taught the
recipient's task with the same total budget. Useful cross-task
information transfer is a reasonable next hypothesis; a resource
advantage remains untested.

### Geometry and costs remain supporting measurements

Median train-anchor mKNN was 0.671. It is not a held-out functional
transfer gate. Neither high similarity nor a visual shared hub proves
useful communication.

Median declared costs were 114,408 FLOPs per rotation fit, 544 per
application and 7,110,000 per cell's training. They are implementation
estimates, not measured processor operations or complete communication
costs. Future comparisons must include anchors, key extraction,
fitting, payloads, application, recipient readout and refresh work.

## Validation and optimization

The original saved summary was recomputed from its per-seed rows and
matched exactly. Before editing the implementation, the complete
eight-seed run was repeated; both the detailed results and summary
matched the original. The same full run after refactoring again matched
exactly, including costs and all controls. Only output-path metadata
differs. The fixture source stayed byte-identical.

The original SVD spent time repeatedly indexing columns through nested
row lists. The refactor stores those columns directly during Jacobi
rotations, preserving arithmetic and iteration order. Four alternating
baseline/candidate process pairs produced identical SVD and fixture
output hashes:

| Timed workload | Original median | Refactored median | Reduction |
| --- | ---: | ---: | ---: |
| Ten SVD inputs | 0.478 s | 0.354 s | 25.9% |
| One small end-to-end fixture seed | 2.022 s | 1.764 s | 12.8% |

The final confirmation pair also improved fixture time, from 2.005 s
to 1.770 s. These are local Windows/Python 3.12 measurements, not live
organism performance or a universal speedup.

| Check | Observed outcome |
| --- | --- |
| Existing latent tests | 15 passed before and after the refactor |
| Generated matrix invariants | Reconstruction, energy, orthogonality and input ownership passed |
| Full repository baseline | 638 tests passed, exit 0 |
| Full repository after refactor | 639 tests passed in 198.328 s, exit 0 |
| Eight-seed repetitions | Exact equality of all original `runs` and `summary` before and after |
| New test lint | Passed |
| Existing in-scope lint | Nine findings remain: two in the module, three in the original tests and four in the frozen fixture; module findings match the saved baseline |

The initial sandboxed repository run encountered Windows temporary-file
permission errors and was interrupted. The baseline and final full
suites above ran with normal temporary-directory access. Both produced
pre-existing socket resource warnings without failing the suite.

Raw logs, before/after outputs, baseline source snapshot, environment
record and comparison script are in
[`results/platos-key/refactor/`](../../results/platos-key/refactor/).
Results are Git-ignored under repository policy. [Doc 105](105-platos-key-application.md)
records reproduction commands and artifact hashes.

## Implementation limitations relevant to integration

Maps copy constructor inputs but remain mutable. Their fit digest hashes
keys rounded to nine decimal places and the fit kind. It is not a full
map-content digest and does not bind all configuration or cell versions.
The API notes were corrected to describe this behavior. Provenance and
staleness checks must be designed before using these records as governed
message identities.

All fixture cells see the same underlying sensor. A degraded test view
is imposed for rescue; autonomous cells with genuinely different
observation histories were not tested. Readouts are linear and the
world is deliberately low-dimensional. There are no multi-hop reasoning,
post-training, ongoing-development or live communication results.
Anchor selection and count have not been swept. Alignment without
paired observations, such as Wasserstein Procrustes, is not implemented.

## Gate disposition and next work

| Gate | Disposition |
| --- | --- |
| K0 math mechanics | Tested; broader numerical correctness is not formally proved |
| K1 fresh-seed transfer | Open; engineering rotation also misses the every-pair random-control rule |
| K2 keys versus answers | Open; no matched-cost answer baseline |
| K3 hub scaling | Open; only four cells and three sub-90% pairs |
| K4 staleness | Open; no post-training map invalidation experiment |
| K5 governed wiring | Open; no representational Exchange integration |
| K6 live read-only view | Open; no hub Observatory integration |

The next useful work is to preregister a matched-cost protocol with
fresh seeds, genuine view or task asymmetry, and answer, ridge and
rotation arms. Specify the paired statistical unit, acceptance rule
and full cost boundary first. If keys then show a useful advantage,
test changing cell versions and anchor-based stale-map detection,
followed by hub size and refresh-cost scaling. Governed wiring and a
read-only live visualization come after those checks.

The defensible finding is that a reproducible standalone latent
alignment mechanism exists and can be made faster without changing
its observed outputs. Its value to the live BrainOS research program
remains a testable hypothesis.
