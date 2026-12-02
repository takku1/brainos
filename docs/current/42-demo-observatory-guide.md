# Demo & Observatory Guide

New measured cyber runs use procedural contexts and two private-copy
training workers. Checkpoints retain their saved modes; **Fresh pop**
starts the new default in a measured run. See
[115: research, implementation, limits and migration](115-procedural-specialization-and-concurrency.md).

Checkpoint shutdown and current source integration are documented in
[92 Observatory integration audit](92-observatory-integration-audit.md).
The live worker saves `latest` every 25 successful cycles. On Ctrl-C,
shutdown finishes the current cycle and saves atomically before closing
the store; additional Ctrl-C signals are ignored during cleanup.

The demo is the live, inspectable face of BrainOS. It is
experiment and operator tooling — not part of the `brainos`
package, and never a source of frozen-protocol evidence.

## What lives in `demo/`

| Piece | Purpose |
| --- | --- |
| `observatory_server.py` + `observatory/` mixins + `web/` front end | Live Developmental Observatory: competence, utility, retention, governance instruments over a running forest |
| `forest_demo.html` | Static forest demo page |
| `intent0.py`, `intent0_env.py` | Intent-0 closed loop + deterministic service environment (doc 21) |
| `intent01.py` | Intent-0.1 attribution harness (doc 22): frontier, ablation, diagnose |
| `visualizer.py` | Tiny throwaway forest visualizer → HTML |
| `_provenance.py` | Fails loudly if `brainos` resolves outside this repo's `src/` |

## Run it

```powershell
py -3 demo/observatory_server.py        # serves the observatory
py -3 demo/intent01.py --mode frontier  # full matrix (slow)
py -3 demo/intent01.py --mode ablation  # 8M ablation only
py -3 demo/intent01.py --mode diagnose  # lag-1 / abstention diagnosis
py -3 -m unittest discover -s tests -v  # 159 tests; includes observatory HTTP smoke tests
```

Exact flags: run any script with `--help` first; flags are the
interface, this doc is not. Stdlib only — no install step beyond
`py -m pip install -e . --no-build-isolation` for the package.

## Reading the observatory honestly

- **"Intent contribution unknown" is a finding, not a bug.** Where
  no counterfactual was run, the UI says unknown. Do not replace
  it with a plausible number (docs 25–26 make this a doctrine:
  UNKNOWN is a representable state).
- **Trigger labels matter.** Every developmental decision in the
  feed is labeled with its actual trigger (scheduled / local-gain /
  probe-gap). In all Intent-0.1 measurements, none was
  intent-driven — that is the result doc 22 exists to record.
- **Timeline lanes are synchronized** so regime shifts can be
  correlated across competence, spend, and edge events.
- **A failing cell staying alive is visible on purpose** (see the
  `n2` probe profile in [41 Results catalog](41-results-catalog.md)).
  The canopy floor protects exploration; the cost is sunlight spent
  on a cell that currently earns little. Both halves are shown.

## Data safety

- `demo/.observatory/live.db` is operator state (~544 MB,
  cycle 5571 at last checkpoint). Back it up before any reclaim,
  experiment, or server upgrade. A dated backup from 2026-11-30
  already exists beside it.
- Reclaim (terminal holdings, revoked/expired permits) runs **only**
  as the explicit operator operation, never inline — audit math and
  refusal semantics depend on it (STATUS). Deletion does not shrink
  the file; `VACUUM` does (~203 MB → ~134 MB on the 2026-12-01 copy).
- Journal events are never deleted, including on reclaim.
- `checkpoints/latest.json` is regenerated continuously; a dirty
  git status for it is normal, not a change to review.

## What the demo is not

- Not evidence: frozen verdicts come only from the runners in
  [40 Module map](40-module-map.md) against their prereg docs.
- Not a deployment path: no auth, no hardening, operator-local.
- Not a place to add package features: mechanisms land in
  `src/brainos` behind experimental flags first (doc 12 rule).

## Reading a cell (doc 72)

Click a node: the CELL panel's **WHAT THIS CELL IS DOING** block
shows the organism's purpose, the cell's objective (its training
loss on the current stream; in CYBER SOC, "detect the <campaign>
campaign"), what it is doing now and who chose that (the
scheduler, for forest cells), and its contribution. Contribution is
*measured* (seasons where it is population-best, or deployment
share under an operator objective), *not yet measured*, or *not
measured*. Those words describe the instrument, never the cell.
The CYBER SOC table shows the same objective, actions and
contribution per sensor; formed identity stays its own column.
