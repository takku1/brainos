# 136 Authorized purpose and evidence contracts (S4)

Status: implemented, opt-in. [ADR 0015](../adr/0015-authorized-purpose-and-evidence-contracts.md)
assigns these contracts to existing kernel/storage/continuation owners.
This is the local S4 slice of doc 127, not production adoption of the complete
Semantic Contracts protocol or a new cognitive controller.

## Authorized purpose owner

`kernel/purposes.py:Purposes` owns immutable `purpose-version` records and
current `purpose-head` pointers in the existing Store. Only configured operator
identities can authorize or revise through the trusted local API. Each record
pins utility unit, positive horizon, named viability predicate and named hard
constraints. Names are data; no code is loaded or evaluated from them.

Learners receive `PurposeView` with get/resolve/guard methods and no public
writer or Store handle. This is capability separation for trusted application
composition, not an arbitrary-Python-code sandbox. Untrusted message fields do
not select the operator issuer. Actual viability/constraint predicates must be
bound and evaluated by trusted application setup; storing names alone does not
enforce an environmental safety property.

`validate_proposal_v2(..., purpose_reader=reader, require_purpose=True)` requires
an explicit pinned `purpose_version`, resolves the current authorized record,
matches units and bounds the proposal horizon. The default flag remains off.
Unknown, missing or stale purpose versions refuse; historical versions remain
readable as history and cannot be reused as current authority.

`PurposeView.guard(proposal)` gives trusted setup a pinned precondition callback.
The existing `governed_job(check=...)` invokes it under the Store transaction
before admission and again before commit. Revision during work prevents the
commit while the existing job machinery retains attempted expenditure.
Completed job retries are historical results, not new dispatch. No second
reservation, valuation or scheduling mechanism is introduced.

Purposes registers with Continuation through a schema-versioned owner adapter.
Because Store already owns the durable records, restore verifies exact state;
it cannot rewrite a later purpose ledger back to an older owner snapshot.
Opening a verified captured DB remains Continuation's separate responsibility.

## Observation timing and configuration

`kernel/evidence.py` validates optional event_time, collected_at, event_id and
configuration id/version. Explicit new times are UTC epoch milliseconds;
missing values remain None. Legacy observed_at stays in its original clock
domain and is never inferred to be UTC or substituted for event time.

Exchange observations accept this metadata and provide a normalized read for
old records. KnowledgeBase consolidates metadata while preserving the first
observation and additional explicitly provided contexts. Repetition from the
same source still does not earn corroboration. No migration/reset is required.

`join_events` requires known source, event identity/time, configuration and
matching environment/scope/principal context. Collection times may differ.
It retains every observation; it does not merge provenance roots, declare
independent support, authenticate a claim or infer a causal mechanism.
Unknown identities remain separate groups.

## Executed evidence

Eleven new tests in `test_purposes_evidence.py` pass: operator-only revisions,
immutable history, learner API/source separation, explicit purpose resolution,
unit/horizon checks, no work before refused admission, paid commit refusal after
revision, successful single commit, atomic journal failure, copied-DB continuation,
legacy unknowns, delayed collection joins and metadata atomicity.

The S4 plus existing epistemic/Exchange regression run passed **51 tests**.
The combined Semantic Contracts/S2–S4 bundle passed **117 tests in 8.301s**.
Default Observatory parity: **120 cycles, digest d563c22e8301725a**.
Artifacts: `results/main-consolidation/semantic-contract-audit.json` and
`results/main-consolidation/purpose-evidence-parity.json`. The full suite reports **934 tests passed in 332.800s**; existing socket
ResourceWarnings remain. Source hashes and complete log are recorded in
`results/main-consolidation/purpose-evidence-integration.json`. PowerShell
returned 1 on redirected stderr despite unittest reporting OK; a zero-exit
stderr control reproduces that wrapper behavior, so the report preserves
both observations rather than claiming a captured native exit code. No live Observatory data was touched.

```powershell
.venv\Scripts\python.exe -m unittest tests.test_purposes_evidence tests.test_epistemic tests.test_exchange -q
.venv\Scripts\python.exe -m tests.run_semantic_contract_conformance --out results\main-consolidation\semantic-contract-audit.json
```

Next AEOD slice: S5 adaptive instrumentation using these explicit metadata and
purpose contracts. Semantic Contracts owner/authentication/experiment gates
remain separately tracked in doc 135; conformance is not cognitive benefit.
