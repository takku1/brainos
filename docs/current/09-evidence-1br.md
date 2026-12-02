# Slice 1B-R Evidence: Validity & Governance Repair (developmental)

Executes `08-prereg-1br.md`. QUAL 903/904 NOT executed — no qual
numbers exist in this file. Analysis on MEASURE seeds (501, 502) only.
Init replicates 21 and 77. All 50 tests green.

## Headline numbers (deployable first, oracle labeled)

| arm   | rep | deploy | ctx   | oracle | compidx | signed | act/dorm | train   | meas  |
| ----- | --- | ------ | ----- | ------ | ------- | ------ | -------- | ------- | ----- |
| C     | 21  | 0.2282 | 0.215 | 0.106  | -0.18   | 0.91   | 0/0      | 2.98M   | 0     |
| C     | 77  | 0.2255 | 0.225 | 0.106  | -0.00   | 0.88   | 0/0      | 2.98M   | 0     |
| F0    | 21  | 0.2247 | 0.209 | 0.097  | -0.14   | 0.89   | 0/0      | 2.98M   | 0     |
| F0    | 77  | 0.2310 | 0.236 | 0.107  | -0.03   | 0.89   | 0/0      | 2.98M   | 0     |
| C-E   | 21  | 0.2209 | 0.210 | 0.101  | -0.09   | 0.92   | 15/1     | 7.01M   | 5.51M |
| C-E   | 77  | 0.2203 | 0.224 | 0.091  | +0.09   | 0.89   | 13/3     | 7.47M   | 4.36M |
| F-E   | 21  | 0.2415 | 0.219 | 0.092  | -0.22   | 0.90   | 15/1     | 7.16M   | 5.52M |
| F-E   | 77  | 0.2050 | 0.228 | 0.102  | +0.14   | 0.90   | 12/4     | 7.37M   | 3.87M |
| F-R   | 21  | 0.2240 | 0.204 | 0.098  | -0.12   | 0.88   | 16/0     | 5.97M   | 6.33M |
| F-R   | 77  | 0.2306 | 0.236 | 0.107  | -0.04   | 0.89   | 16/0     | 5.97M   | 6.33M |
| F-P   | 21  | 0.2100 | 0.225 | 0.098  | +0.00   | 0.88   | 0/0      | 3.41M   | 0     |
| F-P   | 77  | 0.2119 | 0.197 | 0.081  | -0.07   | 0.83   | 0/0      | 3.41M   | 0     |

deploy = label-blind single validation-chosen net. ctx = per-season
choice. oracle = answer-visible per-sample min (bound, not performance).
compidx = fraction of oracle gap captured without labels.

## Reevaluation of 1B claims

- "F-E ≡ F0, edges add nothing": SURVIVES on the honest metric.
  Deploy shows no systematic edge-arm advantage in either replicate.
- "F-P wins": WEAKENED. Best deploy on rep 21, but F-E/77 deploys
  0.2050 and F-P/77 ctx 0.1969 leads its row — capacity helps, not
  decisively, and everything sits in a 0.20–0.24 band.
- "16/16 gate too permissive": SUPERSEDED in form. Margin gate +
  per-block revalidation retain 12–15/16 with demotions journaled
  (1–4 per arm); surviving edges carry small-but-positive removal
  deltas (median 0.014–0.019 learned vs ~0.0 fixed). Promotion is now
  evidence-gated both ways.
- "Errors correlate 0.68–0.88": SURVIVES, stronger. Signed residual
  correlation 0.83–0.92 on fresh-observation recurrences; squared
  0.67–0.86. Complementarity index ≈ 0 throughout: nothing
  complementary exists to share, on this regime family.
- "Communication is cheap": SUPERSEDED. Under complete accounting,
  edge arms consume ~11–13M total (train + declared measurement) vs
  ~3M no-edge. The old claim came from unmetered eval paths.
- "Concentration failure": REINTERPRETED. With the allocation sign
  fixed, Herfindahl sits at 0.125–0.135 (≈ uniform over 8 nets):
  the scheduler now favors improvers instead of punishing them.
  Previous concentration readings were partly the inverted signal.

## Complementarity investigation (before composition)

Apparatus validated by synthetic positive/negative controls
(`tests/test_1br.py`): one-hot complementary errors give signed
r ≈ −1 with static-deploy index 0; identical errors give r ≈ 1.
Applied to the forest: signed r ≈ 0.9, index ≈ 0 — the population
holds redundant, not complementary, competence on these regimes.
Composition is therefore NOT the next step; establishing conditions
for complementarity (heterogeneous experience, competing histories)
is, without hard-coding specialist roles.

## Demo observatory

New SCIENCE view (then `demo/observatory.html`, now `demo/web/`; + `observatory_server.py`):
competence heatmap, edge utility (removal Δ vs traffic), error
structure, retention vs last visit, gain-per-flop productivity,
cumulative governance outcomes, metric definitions. All numbers trace
to engine state on the validation probe; unimplemented mechanisms
remain labeled absent.

## Stop point

No QUAL, no teaching, no joint adaptation, no topology discovery, no
population growth. Original 1A/1B reports preserved untouched.
