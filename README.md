# BrainOS 2.0 — Asynchronous Developmental Neural Ecology (ADNE)

A continuously operating ecology of adaptive computation, not a
task-at-a-time executor. One integrated tree: trusted kernel +
developmental cells + trainable connections + contribution-aware
lifecycle. The old economics track (Taxis) is folded in as
`valuation.py` — a helper, not a second system.

Start with [STATUS](docs/STATUS.md), then
[architecture](docs/current/01-architecture.md) and
[slices](docs/current/02-slices.md).

## Layout

```text
docs/STATUS.md              single source of truth
docs/current/               active spec (two files, not thirty-four)
src/brainos/                one package: kernel + ecology
tests/                      kernel + slice-0 gates
```

`src/brainos-old` is the preserved 1.x reference archive and is not
imported. Model payloads are external assets, never tracked.

## Run

```powershell
py -m pip install -e . --no-build-isolation
py -m unittest discover -s tests -v
```

Stdlib only. No torch, no network, no arbitrary-code execution in the
kernel. Neural weight code lives behind the cell step-function boundary
and stays optional.
