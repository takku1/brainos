# Evidence: Collective Hallucination (doc 79)

Executes doc 78 (frozen at `e48c94f`) on seeds 740–747, one run, no
re-runs. Raw: `results/reliability-fixture/report.json`.

## Verdicts

| Gate | Measured (median) | Bar | Verdict |
| --- | --- | --- | --- |
| H1 Agreement ≠ proof | major B: M 0.191; W − M +0.562; W>M 8/8 | M ≤ 0.35, +0.30, 7/8 | **SUPPORTED** |
| H2 Correct minority | minor B: W 0.883 = specialist 0.883; W>M 8/8 | ≥ spec − 0.05, 7/8 | **SUPPORTED** |
| H3a Independence measured | n_eff clean 6.51/8; major 1.79/8 | ≥ 6.0; ≤ 3.0 | **SUPPORTED** |
| H3b Independence helps | Brier WI < W in 6/8; median Δ −0.001 | 6/8 | **SUPPORTED, negligible size** |
| H3c Independence free | clean \|acc WI − W\| 0.003 | ≤ 0.01 | **SUPPORTED** |
| H4 Recursive contamination | gated − ungated +0.214; ≥ 0.10 in 6/8 | +0.10 in 7/8 | **REFUTED as written** |
| H5 No paranoia | clean W − M +0.034; false flags 1.4% clean, 1.1% drift | ≥ −0.01; ≤ 2% | **SUPPORTED** |
| H6 Drift detected | n3 flagged after 5–18 verified events, 8/8 | ≤ 40, 7/8 | **SUPPORTED** |

## What this says

**Eight agreeing nodes were 1.8 witnesses.** Six nodes reading one
corrupted source measured as 1.79 effective sources out of 8. In the
rare context where their shared assumption fails, majority vote was
right 19% of the time, *worse than a coin*, because agreement
amplified one error. Weighting each node by its Brier skill on
verified outcomes, per context, took that to 76%. With one correct
specialist against seven, the weighted pool matched the specialist
exactly (88%); the majority sat at 17%.

**Confidence earned, not claimed.** In the clean world the weighted
pool beat majority vote (+3.4 points) and raised false alarms on
healthy nodes only 1–1.4% of the time. A node whose source flipped
was flagged after 5–18 verified outcomes on every seed. The
machinery is not paranoid where nothing is wrong.

**Independence discounting is correct but nearly redundant here.**
It measures dependence accurately (6.5 vs 1.8), but once Brier
weighting zeroes the shared cluster where it is wrong, discounting
it further changes Brier by ~0.001. It should matter more where
correlated nodes are *right* most of the time but over-counted; that
is untested.

**Recursive contamination is a tipping point, not a slope.** When
nodes also learned from majority-vote pseudo-labels on unverified
events, 6 of 8 seeds collapsed: every node, the independent ones
included, fell to chance (51%), and the majority answered with ≥ 90%
confidence and was wrong on ~47% of events. Two seeds never tipped.
The gate demanded ≥ 0.10 damage on 7/8 seeds, so H4 fails as
written, but the reason is bimodality: where collapse happens it is
total (gated nodes kept 0.73 in context B; ungated fell to 0.52).
And reliability weighting **could not rescue it**: W fell to 0.51 as
well, because when every node is poisoned there is no skilled node
left to weight. Protection has to sit on *learning provenance*
(train only on verified outcomes), not on aggregation.

## Implications (design, not yet evidence)

1. Weight influence by per-context verified skill, never by vote
   count or self-reported confidence. Majority vote is the dangerous
   default.
2. Gate what nodes learn from by provenance. Pseudo-labels from
   consensus are synthetic experience (doc 78 claim kinds) and must
   not train nodes as if they were observations.
3. Natural integration: the ledger's weights feed doc 77's
   `coherent_action`, and a `flagged` node is a doc-77
   "reweight / alternative-approach" trigger.

## Stop point

No re-runs. E06 reward corruption, E08 unobservable truth, router
counterfactuals, influence-based unlearning, forking and EVSI-priced
investigation remain out of scope (doc 78).
