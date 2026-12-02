# 101 Communication Rev2: G0 audit, source review and slice contract

Status: engineering audit, 2026-12-02. Reconciles the supplied root
`BrainOS_Adaptive_Cognitive_Communication_Rev2.html` (a proposal, not a
validated algorithm) with the implementation, the way doc 95 did for
Rev3. Evidence for the slice built from this contract is in
[102](102-evidence-communication-slice-g1-g4.md).

## Scope decision

The spec gates everything behind its Section 15 slice: G1 transport,
G2 governance, G3 epistemic, G4 economics; learned routing, latent
encoders, mentorship and relationship trials only after those (G5), and
read-only observatory integration (G6) last. This work stops at G4. It
does not change the live organism ("do not change the live organism
solely to make these diagrams appear").

## G0 audit: existing owners

| Spec responsibility (Section 13) | Existing owner | Gap against Sections 06/12 |
| --- | --- | --- |
| Circuit: directed learned computation | `ecology/edges.py` EdgeAdapter, `ecology/forest.py` phase 1 and `_contrib` | Numerical coupling only; keep as the representational channel |
| Medium: scoped pub/sub, bounded transport | `ecology/medium.py` (42 lines): latest-value topics + regulatory plane | No envelope, request/response, cancellation, expiry, idempotency, bound or receipt |
| Activity/Binding | `cognition/activities.py` (Rev3): intention, activity, bind, staged jobs | Present; reused unchanged |
| Research/knowledge | `cognition/epistemic.py`, `cognition/reliability.py` (claim, propagate, verify, lineage_pool, effective_n) | Lineage is advisory data in claims; nothing derives it from records at a transport boundary |
| Kernel: identity, permissions, accounting | `kernel/authority.py`, `kernel/resources.py`, `kernel/governance.py` (`governed`), `kernel/store.py` (savepoint-nested transactions) | Cells have no generation counter, so a retired identity can be confused with a rejoined one |
| Observatory | `demo/observatory*` | Out of scope until G6 |

Conclusion: the transport and identity contract are missing; budgets,
authority, journal, bindings and claim provenance exist and must be
reused, not duplicated ("one authoritative lifecycle per entity; avoid a
parallel runtime or duplicate budget ledger").

## Primary-source review of the spec's citations

| Ref | Claim in spec | Checked against | Verdict |
| --- | --- | --- | --- |
| [1] Zhu, Dastani & Wang 2024 | Comm-MARL survey, nine dimensions | AAMAS journal 38(4), 2024; arXiv 2203.08975 | Confirmed: nine dimensions incl. communication policy, communicatee type, message combination, training schemes |
| [2] Das et al. 2019, TarMAC | Learned targeting, multi-round | ICML 2019, PMLR 97:1538-1546 | Confirmed: signature-based soft attention; the authors report targeting alone is insufficient without multiple rounds. Cooperative benchmarks only, as the spec says |
| [3,4] Transactive memory | Directory updating, allocation, retrieval | Yan et al. review (64 studies); Peltokorpi & Hood 2019 (Topics Cog Sci 11(4)); Palazzolo et al. 2006 | Confirmed as organizational mechanisms; no evidence they transfer to learned cell populations |
| [5] Heemels, Johansson & Tabuada 2012 | Event-triggered timing | IEEE CDC 2012 tutorial, pp. 3270-3285 | Confirmed. Stability results are for control systems, not developmental networks |
| [6] Lamport 1978 | Happened-before ordering | Standard | Confirmed; used as specified |
| [7] 2026 review: causal reasoning, repair, adaptation | Protocol repair lead | Not located at primary-source level | Unverified. A Feb 2026 TMLR survey ("Five Ws of Multi-Agent Communication") exists but could not be matched to this citation. Treat as a lead only, as the spec already does |
| AoI (Section 09) | Age = time since generation of newest usable update | Kaul, Yates & Gruteser, INFOCOM 2012 | Definition confirmed |
| IC3Net (lead list) | Learned when to communicate | Singh et al., ICLR 2019 | Gating to block one's own messages; relevant to the G5 "when" arm |

Gaps the spec itself admits remain open: no systematic review, no
novelty assessment, no replication. Nothing here is evidence that
learned communication helps BrainOS.

## Slice contract (built in `src/brainos/ecology/exchange.py`)

New module, not a Medium rewrite, so Medium keeps its two-plane
invariant. Each row maps a spec requirement to the mechanism and test.

| Spec requirement | Mechanism | Gate |
| --- | --- | --- |
| Sender identity resolved by kernel, not claimed | `Endpoint` handle from `join()`; sender is never a parameter | G2 |
| Generation-checked references; no resurrection | `comm-identity` records with generation; `retire()` cancels/fails open work; rejoin is a new generation | G2 |
| Idempotency scoped by principal, sender, namespace; digest; reject mismatch; tombstones | `comm-idem` keyed by scoped digest, canonical-content digest, never deleted | G1/G2 |
| Charge and effect atomic | `governed()` inside one store transaction with the message write | G2 |
| Bounded queues, backpressure, nothing silently dropped | per-recipient `queue_limit`, refused before any hold; responses exempt (one per request) | G1 |
| Expiry; ack proves receipt only | `expires_at`; `delivered` status; `sweep()` | G1 |
| Request/response, cancellation, no orphan waits | addressed generation answers once; retire or deadline fails open requests | G1/G2 |
| Logical clock max(local, received)+1 | Lamport clock on each identity | G1 |
| Copied evidence never a new observation | roots derived from `comm-observation` and cited messages; may cite only own observations and messages sent or received | G3 |
| Observer purity | `snapshot()` reads only | G2 |
| Matched economics against an ordinary cache | `demo/communication_slice.py` | G4 |

Deliberately not built: semantic schemas beyond the six Section 04
families, latent encoder/decoder versioning and migration (Section 07),
value estimation V_H (Section 08), event-triggered sending, consensus,
partition fencing (single-authority runtime; the spec says not to claim
partition tolerance without fault injection), mentorship, Dark Memory.
