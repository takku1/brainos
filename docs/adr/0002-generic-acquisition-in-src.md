# 0002: Keep acquisition mechanisms in the framework

Date: 2026-12-01. Status: accepted, following the user's explicit boundary.

Context: the first discovery prototype combined reusable learning mechanisms
with an estate-specific control loop. Useful framework mechanisms belong in
`src`; cybersecurity scenarios and adaptations belong in `demo`.

Decision: `brainos.cognition.acquisition.AcquisitionLearner` accepts opaque
source/action choices, JSON observations and measured utility/costs.
`brainos.capabilities.primitives.PrimitiveExecutor` accepts trusted operation
contracts and uses the existing kernel governance primitive. The demo adapts
estate observations, target selection and interventions to those interfaces.

Alternatives: leave all code in the demo (duplicates reusable mechanisms);
put the estate vocabulary into src (couples the framework to cybersecurity);
use generic source contracts plus thin demo adapters (chosen).

Consequences: source-only tests use instruments and laboratory operations,
without importing the demo. Existing framework APIs and the live Observatory
remain unchanged. Supplied UCB/tabular mechanisms remain engineering controls.
Revisit when the acquisition representation or capability contract must change,
with a new ADR; do not rewrite this accepted record.
