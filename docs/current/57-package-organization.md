# Package Organization (refactor record)

`src/brainos` reorganized from 31 flat modules into five
subpackages. No behavior change intended; every historical
import path still works.

## Layout

| Subpackage | Modules | Role |
| --- | --- | --- |
| `kernel/` | contracts, store, authority, resources, development | Trusted substrate: errors/encoding, journal, permits, budgets, spending protocol |
| `ecology/` | cell, medium, scheduler, lifecycle, nets, edges, gating, topology, valuation, complement, seasons, controls, forest, structure | Developmental population substrate + measurement |
| `cognition/` | goal0_seq | Governed cognitive loop (docs 37+46+47) |
| `app/` | runtime | Composition root |
| `experiments/` | exp1a–exp1f, exp_goal0*, goal0 (deprecated) | Batch evidence runners, not live paths |

Dependency direction (enforced by import structure):
kernel ← ecology ← cognition/app; experiments may import
anything; nothing imports experiments except runners.

## Compatibility

Every flat name (`brainos.forest`, `brainos.store`, …)
resolves through one alias finder in `brainos/__init__.py`
(the 31 shim files were removed in the implementation
overhaul): `import brainos.forest` returns the canonical
module object with its canonical spec, so class identity
(`Refused`, `TinyNet`, …) is identical across old and new
paths, and `python -m brainos.<flat>` still runs the
canonical module. Tests and demo application code now
import canonical paths; frozen evidence runners
(`experiments/`, `goal0_seq`, `*_fixture.py`, intent
runners) are byte-unchanged and keep using flat names.
`tests/test_flat_aliases.py` pins all of this.

## Verification

- All 29 canonical modules import; shim identity asserted.
- Full suite green after the move (see commit message).
- `pip install -e .` discovers subpackages; installed import
  resolves to `src/brainos`.
- Demo entry points (`observatory_server`, `intent01`,
  `governed_ops`, `telemetry`) resolve.
- Engineering Goal-0 smoke: 120 episodes after regenerating
  the *engineering* calibration.

## Known consequence (integrity working as designed)

`goal0_seq`'s calibration generator hash covers the module
source, which changed (import lines only). Frozen science
calibration (`results/goal0-science/`, gitignored) therefore
correctly refuses to load post-refactor. This does not affect
doc 56: fresh seeds 200–279 are spent, and any future science
round needs a new manifest + calibration at the new hash
regardless. Do not regenerate the science calibration to
"fix" this — that would silently rebind provenance.
