# Slice-1b Preregistration: Learned Interoperability

Status: PREREGISTERED. Frozen before implementation.
QUAL SEALED: fresh seeds 903, 904. No 1B QUAL execution until the
developmental (MEASURE-seed) results in this protocol are reviewed.
1A QUAL (901, 902) is spent — never used for 1B selection or tuning.

## Primary question

Can independently developed cells learn useful communication that
improves collective performance, adaptation, and retention at matched
budgets — and can it mitigate F0 concentration without homogenizing
the population? Assumed: nothing. Either outcome is a result.

## A. 1A replication

Arms C, F0 on additional TRAIN seeds (21, 22, 23). Same code path as
1A (frozen). Report distributions + paired differences per seed-set:
specialization split, retention ratio, routed qual-proxy on MEASURE
seeds, concentration failure on shifted regimes. No tuning from any
qual data.

## B. Edge object

Bounded, directional adapter i→j with: persistent id, endpoint ids,
input/output contracts (scalar prediction → scalar message), trainable
params (a, b) plus receiver interface weight w (y_j = f(x) + w·m,
m = a·z_i + b), versioned checkpoint, metered flops (train +
inference messages), contribution evidence (removal delta on probe),
lifecycle (proposed → active → dormant → retired). Topology fixed and
sparse (each net ≤2 in-edges: i←i−1, i←i+3 mod 8) — topology
discovery is a later milestone, stated not smuggled. Messages carry
(cycle, value); one-cycle delay keeps execution async, no global pass.

## C. Freeze-first, then adapt

Per block, phase 1: snapshot both endpoints immutable, train (a,b,w)
few epochs, gate on probe true-message vs shuffled-message; promote
passes, dorm the rest. Phase 2: normal cell training with active
edges consulting. No distillation (nobody imitates weights).
Full joint adaptation deferred to 1C — stated, not attempted.

## D. Arms (all: 8 nets, same slots, same CAP, paired seeds 21–23)

- C, F0: no-edge replication baselines.
- C-E: round-robin + learned edges.
- F-E: rho + learned edges.
- F-R: rho + fixed random edges (a,b drawn once, frozen; w trained).
  Separates "any connection" from "learned connection".
- F-P: rho, no edges, hidden 7 (+56 params ≈ edge budget).
  Separates "more capacity" from "information between nets".

## E. Causal proof (measurement, MEASURE seeds + final QUAL later)

Edge removal (zero all actives), shuffled-message, stale-message
(2-block-old cache), per-edge removal deltas. Claim requires:
true > shuffled and true > removed. Graph density and message volume
are never evidence.

## F. Concentration/diversity (no rewards, no floor tuning)

Slot-share Herfindahl, pairwise error correlation, per-regime best-net
identity, retention ratios, edge utilization. Floor stays 4 cycles.
Option-value estimation is a separate investigation, not this slice.

## G. Governance

Edge promotion needs an authority permit; actives immutable during
candidate training; edge flops metered into the same budget;
graph bounded; one-cycle-delayed messages (no recurrent blowup);
no duplicated credit (contribution = removal delta on held probe).

## H. Stop rule

Run all arms, analyze on MEASURE seeds, write evidence, STOP.
QUAL 903/904 executes only after review. Population growth, teaching,
and joint adaptation stay out.
