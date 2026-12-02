# 102 Evidence: Communication Rev2 slice, gates G1-G4

Status: engineering evidence, 2026-12-02. Contract and audit:
[101](101-communication-rev2-audit-and-review.md). No threshold was
preregistered; G4 is reported, not passed on a margin. Engineering
seeds only; no QUAL seeds touched.

## What was built

- `src/brainos/ecology/exchange.py`: `Exchange` and `Endpoint`, a
  bounded, governed message transport over one Runtime (no new ledger).
- `demo/communication_slice.py`: the G4 matched shared-evidence fixture.
- Tests: `tests/test_exchange.py` (23), `tests/test_communication_slice.py`.
- Results: `results/communication-slice-20261202/g4-engineering.json`.

## G1 transport: pass

Delivery with receipt, single delivery, idempotent duplicates with no
second charge, conflicting reuse of a key refused, keys scoped by sender,
cancellation by the sending generation only, expiry, bounded queues that
refuse before charging, responses exempt from the bound (no reply
deadlock), Lamport ordering, request answered once.

## G2 governance: pass, within the single-authority runtime

No double spend: total charged equals the sum of per-message costs under
mixed request, cancel, expiry and respond traffic, the budget audit
balances and no holding is stranded. A failure while writing the message
rolls back the charge and the idempotency key, then a retry succeeds. An
unfunded send writes nothing. A retry after a store restart returns the
original message without a charge; a forged generation is refused. Only
the addressed generation may answer, only after receipt, never after
cancellation. Retiring either party fails or cancels every open request
(no orphan waits); deadlines do the same. A rejoined cell is a new
generation and receives none of the old mail. `snapshot()` never
expires or delivers anything.

Not tested, because nothing in the runtime is distributed: partitions,
split brain, fenced epochs, authenticated transport. Zero observed
violations is not proof of zero risk.

## G3 epistemic: pass

Lineage is derived from records, never from the sender. One observation
reaching a third cell directly and through a forward counts once. Two
cells observing the same source count as two observations of one
source. Citing someone else's observation, or a message never received,
is refused.

## G4 economics: reported, no positive claim

Task: each of two cells estimates a source's rate from 20 samples (200
flops each) plus one private observation (50 flops). 40 engineering
seeds, paired against `independent`; 95% normal intervals.

| Scenario | Arm | Flops | Source queries | B abs. error | Flops saved | B error change |
| --- | --- | --- | --- | --- | --- | --- |
| stable | independent | 8100 | 40 | 0.101 | | |
| stable | shared cache | 4222 | 20 | 0.092 | 3878 | -0.009 [-0.039, +0.020] |
| stable | exchange | 4189 | 20 | 0.092 | 3911 | -0.009 [-0.039, +0.020] |
| drift | independent | 8100 | 40 | 0.062 | | |
| drift | shared cache | 4222 | 20 | 0.241 | 3878 | +0.178 [+0.150, +0.206] |
| drift | exchange | 4189 | 20 | 0.241 | 3911 | +0.178 [+0.150, +0.206] |

Reading:

- Reusing evidence halves cost with no detectable quality loss when the
  world is stable, and is clearly harmful under drift (the negative
  control). Reuse is not free; freshness has to be priced.
- Exchange and the ordinary cache give identical estimates. The 33-flop
  difference is the pricing model (the cache moves the payload twice,
  write then read; exchange once plus a small request), not a mechanism
  advantage; with several readers the cache amortizes its write. What
  exchange adds is lineage and the G1-G3 guarantees, not cheaper
  estimates: it records that B's estimate rests on the same 20
  observations as A's (the pair holds 22 distinct observations, against
  42 under independent querying), which an ordinary cache cannot show.
- Message expiry did not protect against drift: staleness of the world is
  not age of the message. That needs age of information on the
  observations themselves (Section 09), which the records now carry
  (`observed_at`) but no policy uses.

## Next, in gate order

1. Freshness policy using observation AoI, priced against re-query, in
   this fixture (still G4).
2. G5 only after that: an event-triggered "when to send" arm and a
   learned-targeting arm against this fixed transport at matched budgets.
3. G6: expose `Exchange.snapshot()` read-only in the observatory.
4. No live-organism wiring before a G5 result.
