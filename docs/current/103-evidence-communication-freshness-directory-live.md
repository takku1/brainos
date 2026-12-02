# 103 Evidence: freshness, learned whom-to-ask (G5), live wiring (G6)

Status: engineering evidence, 2026-12-02. Continues
[102](102-evidence-communication-slice-g1-g4.md). Engineering seeds only;
the G5 setting was chosen on seeds 500-501 and then run once on
600-619. No QUAL seeds touched. No threshold was preregistered.

## Freshness (closes the G4 open item)

`Exchange.evidence_age()` is age of information (Kaul, Yates & Gruteser
2012): time since the newest observation behind a message was made, not
since the message arrived; a message with no observation has no age
(None), not age zero. The G4 fixture gains a gap of 100 time units
between A's observations and B's need, in both scenarios, and two arms
(40 engineering seeds, `g4-freshness-engineering.json`):

| Scenario | Arm | Flops | B abs. error | Error vs independent | Re-query rate |
| --- | --- | --- | --- | --- | --- |
| stable | exchange (reuse) | 4189 | 0.092 | -0.009 | 0 |
| stable | age-only (reject if > 50) | 8189 | 0.101 | 0.000 | 1.00 |
| stable | verify (6-sample probe, tol 0.2) | 6789 | 0.102 | +0.001 [-0.018, +0.020] | 0.50 |
| drift | exchange (reuse) | 4189 | 0.241 | +0.178 [+0.150, +0.206] | 0 |
| drift | age-only | 8189 | 0.062 | 0.000 | 1.00 |
| drift | verify | 7069 | 0.107 | +0.045 [+0.020, +0.069] | 0.60 |

Age alone cannot tell a drifted world from a stable one when both are
equally old, so an age rule simply re-queries and costs more than not
sharing. A cheap verification probe recovers most of the drift damage
(+0.178 down to +0.045) while saving 1000-1300 flops, but a 6-sample probe
both misses stale evidence (40%) and rejects good evidence (50%). A
sequential test would do better; it was not tuned here.

## G5 first arm: learned whom to ask

`src/brainos/cognition/directory.py`: an expertise directory (transactive
memory, Section 11) learned only from verified outcomes, with discounted
UCB selection for a switching world (Garivier & Moulines, ALT 2011).
Unmeasured pairs report the prior, never a perfect score, and are tried
first; evidence decays so a cell whose competence changed is re-ranked.
It proposes; it grants no authority or budget.

Development finding: the first version stopped exploring (a cell measured
once as poor outscored an untried one), so it never found experts after
they rotated. Fixed by trying untried cells first and discounting.
Exploration scale must match the loss scale: swept on engineering seeds
500-501 only, frozen at explore 0.1, gamma 0.9.

Fixture (`demo/communication_directory.py`): six cells, three topics, one
hidden expert per topic (noise 0.03, others 0.30), experts rotate at the
midpoint, 120 rounds, every message charged through the exchange.
Held-out seeds 600-619, run once (`g5-directory-heldout.json`):

| Arm | Error before / after rotation | Flops per phase | Expert asked |
| --- | --- | --- | --- |
| random | 0.209 / 0.200 | 3528 | 0.17 |
| fixed partner | 0.207 / 0.198 | 3529 | 0.16 |
| **directory** | **0.140 / 0.135** | 3527 | 0.47 |
| broadcast (5 asks) | 0.097 / 0.099 | 17642 | 0.85 |
| oracle (bound) | 0.060 / 0.059 | 3524 | 0.85 |

Directory vs random, paired: -0.069 [-0.076, -0.063] before rotation and
-0.066 [-0.075, -0.057] after; final expert correct 0.95. At equal cost it
captures about 45% of the oracle's gain and survives the rotation.
Broadcast is more accurate at five times the cost. This is a synthetic
task with hidden experts; it is not evidence about BrainOS cells.

Not done in G5: mentorship, archival recall, event-triggered sending.
They remain proposals.

## G6: live wiring, read-only projection

`demo/observatory/framework.py`: each research investigation is one
registered observation; each delivery to a waiter is a charged epistemic
message citing it (idempotent per key and waiter, TTL 50 cycles), sent on
the live training budget and received at once. Coalesced waiters share
one root, so `independent_support` reports 1 observation, not 2.
`block().research.exchange` exposes message counts, charged flops,
active identities and recent deliveries with lineage and age in cycles;
reading it changes nothing (tested). Cell training is unchanged.

Cost on the live economy: one message per delivery (about 170 flops in
the test fixture) against 350,000 flops of income per cycle.

## Remaining

- A front-end panel for `research.exchange` (the observatory front end is
  being split by another work stream; the data is in the snapshot).
- Live cells do not yet ask each other; only research deliveries use the
  transport. Cell-to-cell requests (for example, asking a campaign owner)
  should wait for a verification policy better than the 6-sample probe.
- Mentorship and archival recall (G5 remainder).
