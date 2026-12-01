# Live Run Review: Fresh Cyber Run, Cycles 368–498 (doc 76)

Source: the running observatory (fresh population after the
overhaul), read through its own API (`/api/snapshot`,
`/api/telemetry/export`) at cycle 498. Reference design:
`BrainOS_Observatory_Architecture.html` (projections, inspector
contract, acceptance criteria). Read-only review; nothing in the
live run was modified.

## What the data says

| Signal | Measured | Meaning |
|---|---|---|
| Compute split (130-cycle window) | training 7.4% · communication 48.5% · measurement 44.1% | Learning gets a sliver of the work |
| Per cycle | train 113k · messages 737k · measure 670k vs income 350k | Messages alone spend 2× income |
| Reserves | 7.7M → 5k (0.06%) over 130 cycles | The budget is exhausted again (same path as the crashed pre-overhaul run) |
| Cell-cycles | learning 311 · consulting 685 · starving 22 · idle 18 | Cells mostly talk, rarely train |
| Error by campaign, early → late | insider 0.45 → 0.42, ransomware 0.32 → 0.32, phishing 0.30 → 0.26; baseline/ddos ~0.07/0.12 flat | The hard campaigns are not being learned |
| Diversity | 6.9e-5 → 6.4e-5 | Eight cells are near-clones |
| Structure | 10 added, 10 removed, 17 competitions (15 kept both) | Churn without resolution |
| Edges | 23 active; removal tests show most help their target (Δ up to 0.06 MSE), a few ≤ 0 | Messages carry value, but nothing prices that value against the training they displace |

Root cause: in `Forest.run_custom_cycle`, phase 1 (consultation,
edge gating) runs before training slots, and consultation is
charged to the same training budget. Communication therefore has
first claim on every cycle's funds; training runs on the
remainder. With eight cells and dense edges, messages consume the
whole income. This is the missing developmental selector (doc 71
A1) showing up live: no mechanism compares a message's measured
value with the training it displaces.

Second finding: the live demo still uses the population mechanics
that docs 65/66 showed do not differentiate on this environment
(near-clones, hard campaigns flat). The mechanism that did
organize usefully (interference-driven fission with
responsibility routing, doc 75) is not in the live loop.

## Changes made (this round)

- **Forest (core, opt-in):** `comm_cap` per cycle on the training
  budget; messages beyond it are not delivered (same semantics as
  an unpaid message). Default `None` = historical behaviour, so
  every frozen experiment is unaffected.
- **Observatory economics:** consultation may use at most
  `comm_share` (default 0.35) of per-cycle income; the expensive
  science block (per-edge removal tests) runs every `science_every`
  (default 5) cycles. Both adjustable live (`economics` control,
  HEALTH tab).
- **Edge value now has a cost:** science edge utility records each
  edge's flops, so value per Mflop is shown.
- **Stable ids (bug fix):** pruning a founder before any child
  existed let the next child reuse its name. Prunes now report the
  retired id to the allocator; ids only move forward.

## Tab audit: does each view provide value?

| Tab | Before | After |
|---|---|---|
| HEALTH (new, default) | – | Ranked findings with evidence and lever; compute split; income vs spend and runway; error per campaign early vs late; organization (diversity, differentiation, learning share, churn); edge value vs cost; live economics controls |
| INTENT | Empty in cyber ("no active intent") | Purpose → objective → intent → action → selected-by → contribution per cell (doc 72 record); states plainly that no cell has self-selected intent |
| FOREST / CIRCUIT / CELL | Cellular projection (graph, focus, inspector) | Unchanged: the architecture page's cellular projection |
| SCIENCE | Edge utility showed value and traffic only | Adds cost and value per Mflop; non-positive value highlighted |
| TELEMETRY | Raw JSON dumps of store records, diagnostics, burn, events | Readable sorted lists; diagnostics table unchanged |
| CYBER SOC | Domain translation of the same measurements | Unchanged; note that incidents/contained/compromised are translations of probe error, not detections |

Mapping to the architecture page's three projections: cellular =
FOREST/CIRCUIT/CELL (exists); intent = INTENT (node-level record
exists; no commitments graph yet); conceptual = not built (needs a
representation that holds concepts, doc 71 D). Per the page's own
rule, no tab manufactures concepts or intents to fill space.

## Recommended next steps

1. Restart the live server (resumes from checkpoint) so the
   communication cap and HEALTH block take effect; watch whether
   training share and the hard campaigns move.
2. Bring doc 75's mechanism into the live loop behind a flag:
   responsibility routing plus interference-driven fission,
   instead of copy-division of strained parents.
3. Replace the fixed cap with the doc 71 A1 selector: messages,
   training and structural operations compete on measured value
   per flop.
4. Architecture-page prerequisites before richer views: stable
   cross-view ids (fixed for cells here), a shared time cursor,
   and evidence drill-down from every displayed number.
