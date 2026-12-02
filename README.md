# BrainOS 2.0 — resource-bounded developmental intelligence

BrainOS is an experimental architecture for resource-bounded
developmental intelligence. Its central research question is
whether a minimal computational organism can progressively
acquire, revise, combine, and organize its capabilities in
response to environmental information and authorized purposes.

Rather than prescribing a fixed cognitive architecture, BrainOS
investigates the mechanisms through which useful cognitive
organization can develop: learning, communication, specialization,
goal formation, and structural plasticity. All developmental
activity operates within a governed substrate that enforces
authority, resource conservation, provenance, and evidence-based
evaluation.

Complexity is not an objective. Additional capabilities and
organization must demonstrate their value against simpler
alternatives. Emergent intelligence is the research hypothesis,
not an assumed property of the implementation.

ADNE (Asynchronous Developmental Neural Ecology) is the current
architectural approach — one package (`src/brainos`) holding the
trusted kernel and the ecology — not the definition of the whole
research program.

Start with the [current architecture](docs/current/01-architecture.md)
and [STATUS](docs/STATUS.md). The
[BrainOS 3 architectural study](docs/current/107-brainos3-architectural-audit.md)
contains the accepted working direction, ownership map, migration plan and
lifetime benchmark. [Incremental execution](docs/current/121-migration-phase-execution.md)
records opt-in recovery/contracts and a cognitive engineering pilot; later
scientific and live-integration gates remain open.
Use the [documentation index](docs/current/00-index.md) for research and
historical evidence; superseded architecture inputs are in the archive.

## Where the project stands

Forest ecology, composition, and peer teaching are measured
(mostly honest negatives; teaching conditionally positive).
Intent-0/0.1 showed a simple monolith beating developmental
machinery per flop, and all development firing alongside — not
because of — intent. Goal-0 (endogenous goal formation, frozen
protocol [doc 37](docs/current/37-goal-zero-protocol.md) as amended
by docs 46/47) ran on fresh seeds: formation PASS, developmental
success not passed ([doc 56](docs/current/56-evidence-goal0-science.md)).
The cyber ecosystem is the first application track (docs 61–66). Details
and verdicts: [STATUS](docs/STATUS.md) and the
[results catalog](docs/current/41-results-catalog.md).

## Layout

```text
docs/STATUS.md              single source of truth
docs/current/               active docs (see 00-index.md)
docs/archive/               superseded docs (policy in 00-index.md)
src/brainos/                one package (see 40-module-map.md):
  kernel/                     trusted substrate: journal, permits, budgets
  ecology/                    cells, edges, scheduler, valuation, forest
  cognition/                  governed Goal-0 loop (goal0_seq), research service (epistemic)
  app/                        composition root (Runtime)
  experiments/                batch evidence runners (not live paths)
demo/                       observatory, cyber ecosystem, fixtures (see 42, 61)
results/                    evidence artifacts, gitignored (see 41-results-catalog.md)
tests/                      kernel, ecology, cognition, slices and demo checks
```

`Z:\brainos-old` is the preserved 1.x reference archive and is not
imported. Model payloads are external assets, never tracked.

## Run

```powershell
py -m pip install -e ".[test]" --no-build-isolation
py -m unittest discover -s tests -v
py demo/observatory_server.py   # live observatory (see doc 42)
```

Stdlib only. No torch, no network, no arbitrary-code execution in
the kernel. Neural weight code lives behind the cell step-function
boundary and stays optional.
