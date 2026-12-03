# 135 Semantic Contracts: conformance and integration gates

Status: prototype in tests; **not complete protocol qualification or production
integration**. Owner direction: standalone tests, repair, documented evidence,
then implement. [ADR 0014](../adr/0014-semantic-rev9-conformance-before-integration.md)
records that order. The feature name is **Semantic Contracts** in maintained
code and documentation. Revision numbers identify the supplied historical
proposal only; the source HTML and accepted ADRs retain their original names.
The active S3–S9 objective remains unchanged; production integration remains
gated by the requirements below.

## Source and normative precedence

Read `BrainOS_Semantic_Contracts_Rev9.html`, including all normative prose in
sections 10 and 11, extracted record schemas and JavaScript schema literals.
Sections 10 and 11 jointly define the candidate protocol. Sections 1–9 and
browser calculators are explanatory/synthetic; zero-digest examples are shape
fixtures, not executable authorizations. The supplied HTML is unchanged.

Direct review of [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785),
[JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) and
[RFC 9421](https://www.rfc-editor.org/rfc/rfc9421) informs the harness. These
standards do not establish security of the proposed BrainOS protocol.
Existing `kernel/contracts.encode` is not RFC 8785 JCS and must not be relabeled
or replaced in historical Store hashing. No production semantic registry,
controller, scheduler or authority store has been added.

## Current standalone evidence

`tests/semantic_contract_reference.py` extracts seven schemas directly from HTML without
executing it. Test-only `jsonschema` and `rfc8785` packages validate schema and
canonicalization behavior. Node's native primitive serialization and UTF-16 key
ordering provide an independent reference for numeric/Unicode vectors.

The earlier bundle had **81 passing tests in 16.153 seconds**: 20 verifier,
27 lifecycle, 9 alias and 25 S3/S2 tests. No skips. Covered cases include:

- Strict/flexible schema routing and unsupported versions; flexible claims
  never become an action; alias-generation pairing; authenticated fixture
  identity and community/session membership.
- Canonical domains, exact top-level exclusions for pre-permit/final digests,
  absent versus empty fields, duplicate keys, Unicode, safe integer range,
  finite numbers, depth and UTF-8 byte limits.
- Trusted fixture contract/reviewer approval, immutable sequential versions,
  current pointers, scoped dependency identity, grant and permit bindings,
  approval revocation, unavailable registry and clock rollback.
- Argument-invalid yet envelope-valid messages; unknown/stale/tampered records;
  nonempty provenance and direct-observation distinction; required evidence,
  qualifications and write permits resolved from the contract.
- Independent probe manifest/oracle binding, 20 routine/20 boundary/10 critical
  screening, critical failures, exact 95% threshold, duplicate semantic case
  IDs, changed competence, and rejection of an unqualified adapter chain.

The first run exposed two genuine prototype defects: a character count allowed
oversized multibyte payloads, and permit validation incorrectly required expiry
equal to request expiry. Both failed before repair and now pass. An additional
duplicate-case fixture initially duplicated the entire object, causing schema
rejection before the intended semantic check; it now uses different records
with the same case ID, demonstrating why uniqueItems is insufficient.

```powershell
.venv\Scripts\python.exe -m pip install -e ".[test]"
.venv\Scripts\python.exe -m unittest tests.test_semantic_contracts -v
.venv\Scripts\python.exe -m tests.run_semantic_contract_conformance --out results\main-consolidation\semantic-contract-verifier.json
```

Four deliberate in-memory verifier mutations were detected by assertion
failures, with zero harness errors: character-count size limits, self-bound
permit digests, ignored current-contract pointers and ignored critical probe
failures. The first mutation harness attempts had exception-class/malformed-
permit errors and were rejected as evidence before the corrected run.
Artifact: `results/main-consolidation/rev9-verifier-mutations.json`.

The complete regression run passed **859 tests in 263.814 seconds**. Three
additional adversarial test methods were added after that run's discovery;
the subsequent 45-test focused bundle covers them. No production implementation
changed after discovery. Socket ResourceWarnings remain from the existing
suite. The standalone runner records exact HTML/code hashes and dependency
versions, reports all remaining protocol gates, and never marks full protocol
completion from these focused passes.

## Durable lifecycle and recovery evidence

`tests/semantic_contract_lifecycle.py` uses the existing Store and Budgets in
temporary databases. A separate persistent endpoint fixture supplies conditional,
idempotent operations and authoritative lookup. The fixture registry is persisted
only for test restarts; it is not a proposed replacement authority store.

Replay is scoped to authenticated sender/key and canonical payload. Expiry is
checked before lookup. Authenticated invalid proposals receive durable rejection;
unattempted reservations release; attempted work remains charged. Internal state
mutation, scoped version updates and outcome receipt commit in one transaction.
Two charged attempts at one fence yield one mutation; the other fails. Recovery
can fence a paused internal attempt before it resumes.

External response loss and receiver death lead to lookup, never another apply.
Unknown effects remain RECONCILING beyond the caller deadline. An unresolved
receipt remains immutable; later verified reconciliation appends a linked receipt.
Applied writes require a matching paid settlement, scoped post-version and
application time. Reads carry `not_attempted` mutation status and do not mutate.
Malformed endpoint evidence stays unresolved. Tenant/environment/resource scope
is part of resource identity, including when local resource names coincide.

Six subprocess drills use `os._exit(91)` without cleanup: after reserve, after
charge, inside uncommitted mutation, after external effect, and after internal
and external commits. Recovery verifies target effect counts, zero remaining
holds, balanced ledgers and preserved charges. These are additional to Python
exception-injection cases; graceful unwinding is not substituted for process death.

Discriminating tests exposed and repaired read/write confusion at the endpoint,
stale post-version pointers, missing durable refusals, missing preflight resource
fences, acceptance of a forged settlement reference and a recovery/commit race.
Another counterexample committed an old write after grant revocation/restoration.
The fixture now issues generations per exact authority scope and permanently
retires revoked permits; it does not revive old admitted work or invalidate
unrelated scopes through a global barrier.

## Bounded flexible alias evidence

`tests/semantic_contract_aliases.py` uses existing `governed_job` admission and
settlement, not another ledger or scheduler. Active entries are bounded per
authenticated sender/session across communities. TTL, use and disagreement
limits are exclusive. Dependencies are rechecked before expansion, including
before returning a cached job result. Unknown/expired generations require
clarification. Expired entries are removed before deterministic lowest-value
eviction; generation counters and tombstones survive eviction and restart.
Use/disagreement updates are atomic and message-bound; replay cannot add a use.
Expansion returns flexible data and cannot produce a permit or strict reference.

Two further counterexamples retained a new alias meaning using an old generation's
value score and admitted oversized multibyte expansion text. Value estimates now
bind their generation; identifier and expansion limits count UTF-8 bytes.
Concurrent-use and unfunded-creation tests pass. Scoring inputs remain trusted
fixture observations; downstream value and calibrated pricing are not qualified.
Prototype prices (10 per execution, 1 per alias job) are declared fixture units
routed through the FLOP ledger, not measurements of hardware FLOPs. They cannot
establish a physical compute bound or a production economic advantage.

## Independent oracle and ordered-chain checkpoint

The verifier initially accepted a known oracle name/public manifest digest
without any actual score receipts. That counterexample failed before repair.
It now resolves authenticated per-case scores, verifies their context,
issuer/scope/version and lifetime, checks qualifier flags against the oracle,
and checks critical typed-field round trips independently of aggregate pass
claims. Manifests are independently authored, content-hashed and frozen.

Full chains require current authenticated adapter metadata, exact direction
and adjacency, current endpoint competence, an authoritative receiver route,
edge qualification and independent whole-ordered-chain scores. Repeated adapter
identities are allowed only for their exact qualified sequence; eight calls
pass and nine refuse. Tests cover every permutation of three edges, stale
versions, wrong routes, missing edge/whole receipts, genuine 95% boundaries and
critical failures. This remains metadata/oracle-fixture conformance, not an
evaluation of a learned codec.

Eleven new qualification tests pass. That checkpoint combined standalone bundle:
**92 tests passed in 18.988 seconds**, no skips. Exact source identities:
`results/main-consolidation/semantic-contract-qualification.json`. The earlier
898-test regression remains scoped to its prior source snapshot.
These results inform S4's local purpose/evidence design (ADR 0015), without
moving the test registry into production or claiming complete protocol adoption.

Earlier integrated regression: **898 tests passed in 264.200 seconds**, zero
failures or skips, including the renamed modules and abrupt-death cases.
The existing socket ResourceWarnings remain. Source hashes and run scope are
recorded in `results/main-consolidation/semantic-contract-integration.json`.
No running Observatory store, committed evidence, commit or deployment changed.

## Remaining gates before integration

| Requirement | Current evidence | Next proof |
| --- | --- | --- |
| Durable lifecycle, reservations, idempotency and deadlines | Temporary-Store tests pass, including separated active/history/replay retention | Existing production owners/dispatcher integration and operational cost bounds |
| Commit-time scoped CAS | Concurrent attempts and recovery fencing pass | Actual resource owner adapters and endpoint fencing contracts |
| External effects and interruption | Six abrupt-death drills and ambiguous-result tests pass | Authenticated production endpoint receipts; no assumption that arbitrary endpoints satisfy the fixture contract |
| Outcome receipt semantics | Paid settlement, post-version checks and immutable reconciliation chains pass | Existing artifact/receipt owner adapter and trusted issuer integration |
| Alias budgets, eviction and generations | Nine standalone tests pass | Production owner wiring, value calibration, bounded overhead and transitive dependency invalidation |
| Adapter chains | Eleven qualification tests cover edge/whole receipts, all three-edge permutations, repeated identities and eight-call bound | Actual adapter-owner integration and held-out codec benefit/privacy evidence |
| Evidence authenticity and manifests | Independent authenticated per-case receipts, frozen manifest and critical-field checks pass | Existing production issuer/oracle/evidence owner adapters and operational qualification |
| Investigation escalation | Not implemented | Existing Activities owner/cap/deadline, deduplication, unresolved-at-deadline handling |
| Privacy/poisoned codecs | No codec implemented | Isolation and leakage tests before optional codec promotion |
| Four-arm evaluation/C0 | HTML remains synthetic | Freeze pilot/evaluation protocol, matched worlds/costs and required aggregate/bootstrap/multiplicity rules |

## Implementation-driven audit amendments

The supplied source proposal remains frozen (SHA-256
`b93da1de6f3383e994bffa2a6e88fb61715faf8ec011eb642e4c1939daae62f0`).
The owner's static findings were tested before classification. Five were
reproduced in the laboratory and repaired:

- Authenticated account-existence evidence incorrectly sufficed for a permission
  review. Evidence content is now retrieved by its canonical domain-separated
  digest and checked for integrity/size. A trusted, current, contract-digest-bound
  criterion selects registered predicate code. The fixture independently derives
  excess permissions from a subject's snapshot and allowed-permission policy;
  it does not trust a payload's claimed conclusion. Irrelevant, missing, tampered,
  conflicting, wrong-subject or malformed observations refuse. Criteria are
  trusted policy/capability-owner data, not new wire fields or an agent controller.
- Two concurrent recovery workers published duplicate terminal receipts. A late
  timeout also regressed COMMITTED to RECONCILING. Terminal publication is now
  idempotent, transitions are monotonic and conflicting late evidence creates a
  separate incident without rewriting the historical request/receipt.
- An endpoint mutated after authority changed between receiver validation and
  dispatch. The fixture endpoint now owns and transactionally checks its own
  grant/permit generation, payload/scope binding, expiry and resource CAS fence
  in the same Store as mutation. Receiver prechecking is not substituted for
  endpoint enforcement. Fixture authentication remains an assumption; arbitrary
  apply/lookup implementations are not thereby qualified.
- Completed records exhausted the active-request limit. Active requests now
  contain only nonterminal work; terminal history and immutable receipts are
  separate. Replay tombstones retain at least expiry+5,000ms, then reclaim.
  A historical key index still prevents intentional key reuse. Unknown effects
  never reclaim. Separate active, replay and history caps reserve retention
  slots before work and impose explicit backpressure; unexpired protection or
  audit history is never silently evicted to make room.

Repeated schema extraction/compilation is also removed from the fixture hot
path. Bounded caches hold immutable serialized source/validator versions; public
copies cannot poison cached schemas. A call-count test proves one HTML parse
across repeated registry construction and checks reused validators. Production
code does not import this fixture or parse the design HTML. Full fixture-registry
reconstruction remains laboratory scaffolding and must not be ported as a live
owner or used to claim negligible verification cost.

Fourteen targeted audit tests pass, including evidence sufficiency, independently
enforced endpoint fences, concurrent reconciliation, retention boundaries,
unknown-effect preservation and validator isolation. S4's actual local source
contracts are documented in [136](136-authorized-purpose-and-evidence.md).
Current combined conformance/S2–S4 bundle: **117 tests in 8.301 seconds**,
zero failures/skips; default 120-cycle parity remains `d563c22e8301725a`.
Artifact: `results/main-consolidation/semantic-contract-audit.json`.

These amendments do not convert fixture attestations into production
authentication, qualify learned alignment or price all physical verification,
maintenance and storage work. Those remain production/evaluation gates. The
permission predicate is one controlled fixture capability, not a hardwired
cybersecurity taxonomy in the engine.

The prototype supports a bounded argument-schema vocabulary; arbitrary regular
expressions/references refuse rather than being treated as validated. Its
registry is trusted test setup, not authenticated transport or a production
issuer service. It conservatively requires direct observations for the tested
consequential contract. No broad interoperability or perfect-behavior claim is
made. Finite conformance, complete candidate-protocol implementation and
scientific efficacy remain separate gates.

## Latest integration acceptance

The S4/audit source snapshot passed **934 unittest tests in 332.800s**.
The complete log and 287 source hashes are retained in
`results/main-consolidation/purpose-evidence-integration.json`. Existing socket
ResourceWarnings remain. PowerShell reported wrapper exit 1 on redirected
stderr while unittest reported OK; a separate zero-exit stderr control
reproduced that wrapper behavior. The native process exit was not separately
captured. The 117-test focused result and parity digest above remain current.
Concurrent unrelated representation experiments are outside this claim.
