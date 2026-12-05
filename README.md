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

[Developmental Reentrant Cognitive Field (DRCF)](docs/current/152-developmental-reentrant-cognitive-field.md)
is the proposed synthesis of Plato's Key interoperability, developmental
organization and persistent collective identity through recurrent interaction.
It remains a research hypothesis; O1-O4 integration and local competence take
priority over implementing collective workspaces.

ADNE (Asynchronous Developmental Neural Ecology) is the current
architectural approach — one package (`src/brainos`) holding the
trusted kernel and the ecology — not the definition of the whole
research program.

Start with the [architecture contract](docs/ARCHITECTURE.md) (the BrainOS 3
target, settled decisions and work packages) and [STATUS](docs/STATUS.md)
(progress against it). The [current architecture](docs/current/01-architecture.md)
describes what runs today. The
[BrainOS 3 architectural study](docs/current/107-brainos3-architectural-audit.md)
contains the accepted working direction, ownership map, migration plan and
lifetime benchmark. [Incremental execution](docs/current/121-migration-phase-execution.md)
records opt-in recovery/contracts and a cognitive engineering pilot; later
scientific and live-integration gates remain open.
Use the [documentation index](docs/current/00-index.md) for research and
historical evidence; superseded architecture inputs are in the archive.

## Where the project stands

The governed runtime and the neural ecology are implemented and tested
(current counts in STATUS). Many cognitive mechanisms exist as opt-in modules or
research fixtures with frozen, fresh-seed results; they do not yet run as
one developmental loop in the live organism. The current priorities are
integration gates, in order: concurrent activity execution, the S6
competence acquisition loop, learned consultation and organizational
memory inside existing owners, then one cumulative lifetime experiment.
Details: [STATUS](docs/STATUS.md). Earlier findings (forest ecology,
Intent-0, Goal-0) are in the [results catalog](docs/current/41-results-catalog.md).

## Layout

```text
docs/STATUS.md              single source of truth for progress
docs/ARCHITECTURE.md        normative BrainOS 3 contract
docs/inventory.toml         class of every module (enforced by tests)
docs/current/               active docs (see 00-index.md)
docs/adr/                   accepted architecture decisions
docs/specs/                 owner design specifications (HTML)
docs/archive/               superseded docs (policy in 00-index.md)
src/brainos/                one package (see 40-module-map.md):
  kernel/                     trusted substrate: journal, permits, budgets, governance
  ecology/                    cells, edges, scheduler, valuation, forest
  cognition/                  activities, inquiry, epistemic research, development
  capabilities/               optional governed capabilities (instruments, semantic, local model)
  app/                        composition root (Runtime)
  experiments/                batch evidence runners (not live paths)
demo/                       observatory, cyber ecosystem, research fixtures (see 42, 61)
experiments/                frozen preregistration, provider pins, FROZEN.sha256
tools/                      recovery drill, parity, probes, architecture facts
results/                    evidence artifacts, gitignored (see 41-results-catalog.md)
tests/                      kernel, ecology, cognition, semantic contracts, demo checks
```

`Z:\brainos-old` is the preserved 1.x reference archive and is not
imported. Model payloads are external assets, never tracked.

## Run

```powershell
py -m pip install -e ".[test]" --no-build-isolation
py -m unittest discover -s tests -v
py -m unittest tests.test_architecture   # boundaries, inventory, frozen evidence
py tools/architecture.py reach           # live module reachability
py demo/observatory_server.py   # live observatory (see doc 42)
py -m demo.origin_development --work-dir results/origin-demo --steps 3  # opt-in O1 slice
```

The O1 slice starts one generalist and follows research-derived component
references without supplied threat departments. Its scope, continuation command
and remaining qualification gates are in [doc 149](docs/current/149-minimal-origin-application.md).
It uses isolated state. The previous fixture run is archived in
`demo/preserved/live-run-pre-origin-20261205`; its complete original data
directory is retained there as `original-state`. The live demo keeps the
existing Observatory UI and starts with `py demo/observatory_server.py`, using
fresh state in `demo/.observatory`. The separate Origin monitor is an unused
prototype; its O1 acquisition loop is not yet wired into the Observatory.

The core package is stdlib only, with no torch and no arbitrary-code
execution in the kernel. Network access is limited to the optional local
model capability (loopback Ollama, off by default). Research fixtures in
`demo/` need numpy and scipy: `py -m pip install -e ".[research]"`.
Neural weight code lives behind the cell step-function boundary.
