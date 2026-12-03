# 0013 Exact bounded-error model tracking

Status: accepted for the opt-in S3 implementation.

## Context and decision

Doc 127 S3 requires complete-history consistency under process and measurement
bounds, including initial-state ambiguity and explicit regime cuts. Independent
sample residual tests cannot satisfy that requirement. No current owner exists.

Use a finite family of scalar affine models. A model declares id/version,
`dynamics={a,b,c}` for `x_next=a*x+b*u+c+w`, and a list of versioned observation
configurations `{id,version,scale,offset}` for `y=scale*x_next+offset+v`.
Bounds are symmetric closed intervals for w and v. Initial states are a finite
union of closed intervals per model. Maintain the exact reachable union:
affine propagation plus process bounds, intersected with the measurement
preimage. Merge only overlapping/touching intervals, preserving real gaps.
Use rational arithmetic on declared inputs. This is exact for this model class,
not an implementation of arbitrary nonlinear or vector-state identification.

Each update stages all candidates before replacing state. Rejected/failed input
does not partly prune models. Missing observation configurations refuse rather
than asserting inconsistency. Empty sets stay empty until an explicit recorded
regime cut; cuts retain all previous evidence. Restore validates by replaying
against trusted setup before adopting state. No executable callbacks are loaded
from snapshots. S2 receives candidate identities through an explicit trusted
registry adapter; interval membership is never converted into probabilities.

## Alternatives

- Independent residual checks: cheaper but fail the required trajectory semantics.
- A state grid: supports nonlinear dynamics but can silently discard feasible
  continuous trajectories. Would need conservative enclosure semantics first.
- General interval callbacks: broader, but arbitrary nonlinear interval
  extensions are usually conservative, not exact. Defer to an explicitly
  different model class with its own verification contract.
- No implementation: preserves the gap preventing S6 integration.

## Verification and rollout

Test the disjoint-initial-state counterexample, process/measurement boundaries,
negative/zero observation scales, interval gaps, empty-set S2 refusal, drift cuts,
atomic errors and JSON restore/replay. Compare generated zero-noise finite
cases to independent complete trajectory enumeration. Keep this component
opt-in. It does not authorize actions, choose priors, or change the live DB.
Revisit when S6 requires vector states, nonlinear dynamics or a bounded online
state-space reduction; preserve the exact-family contract instead of hiding an
approximation behind it. Implementation owner: lead. No new dependency.
