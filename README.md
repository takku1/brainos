# BrainOS 2.0 — Asynchronous Developmental Neural Ecology (ADNE)

A continuously operating ecology of adaptive computation, not a
task-at-a-time executor. One integrated tree: trusted kernel +
developmental cells + trainable connections + contribution-aware
lifecycle. The old economics track (Taxis) is folded in as
`valuation.py` — a helper, not a second system.

Start with [STATUS](docs/STATUS.md), then the
[documentation index](docs/current/00-index.md),
[architecture](docs/current/01-architecture.md) and
[slices](docs/current/02-slices.md).

## Where the project stands

Forest ecology, composition, and peer teaching are measured
(mostly honest negatives; teaching conditionally positive).
Intent-0/0.1 showed a simple monolith beating developmental
machinery per flop, and all development firing alongside — not
because of — intent. The current frontier is Goal-0: endogenous
goal formation, now a frozen protocol
([doc 37](docs/current/37-goal-zero-protocol.md)). Details and
verdicts: [STATUS](docs/STATUS.md) and the
[results catalog](docs/current/41-results-catalog.md).

## Layout

```text
docs/STATUS.md              single source of truth
docs/current/               active docs (00 index + 01–45, see 00-index.md)
docs/archive/               superseded docs (none yet; policy in 00-index.md)
src/brainos/                one package: kernel + ecology (see 40-module-map.md)
demo/                       observatory + Intent-0/0.1 demo code (see 42-demo-observatory-guide.md)
results/                    evidence artifacts per slice (see 41-results-catalog.md)
tests/                      21 files, 159 tests: kernel + ecology + slices + demo
```

`Z:\brainos-old` is the preserved 1.x reference archive and is not
imported. Model payloads are external assets, never tracked.

## Run

```powershell
py -m pip install -e . --no-build-isolation
py -m unittest discover -s tests -v
py demo/observatory_server.py   # live observatory (see doc 42)
```

Stdlib only. No torch, no network, no arbitrary-code execution in
the kernel. Neural weight code lives behind the cell step-function
boundary and stays optional.
