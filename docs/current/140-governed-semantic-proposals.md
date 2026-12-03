# 140 Governed semantic proposals and local engineering pilot

Status: optional capability implemented and engineering-tested. The local model
is configured and pinned for experimental use. **S6 learning, complete activity
integration and S9 scientific qualification remain unfinished.**
[ADR 0017](../adr/0017-governed-semantic-proposal-capability.md) records the owner's
Q1 decision before the pilot: local model assistance alongside structural-only
learning, $0 external API cap, and independent evaluation without model access.

## Ownership and trust

`capabilities/semantic.py:SemanticProposer` uses existing governed jobs and Store
records. Trusted setup supplies a transport, identity and access/purpose guard.
No new controller, scheduler, authority owner or knowledge database is added.
Runtime dependencies remain empty. Live Observatory defaults are unchanged.

The capability reserves a call and token bounds before inference. Failures keep
the conservative reservation charge. Unknown/interrupted requests are explicitly
reconciled, never automatically resubmitted. Exact requests, received responses,
source/configuration digests, actual usage and unverified proposals are retained.
Malformed JSON/Unicode and identity drift refuse promotion. A valid response
remains unverified data; no SQL, model-supplied code, tool call or permit executes.

The actual usage measurements and conservative ledger charges are separate.
The current governed-job mechanism charges the reserved token cap, not a claim
that all those tokens were generated. Schema-validation CPU measurements can
quantize to zero; that does not make verification free. Independent semantic
qualification is a separate S6 cost and has not occurred in this pilot.

The local disable barrier waits for an in-flight capability call and blocks all
later calls, including historical provider keys. An existing Purpose revision
can persist the access fence across restart. S6 must additionally remove every
semantic/relay handler from all cells and prove indirect-access isolation.
A client timeout is not evidence that backend inference stopped. The local
barrier and tests do not establish complete global evaluation isolation.

`RecordedSemanticProvider` replays an exact pinned request. Ambiguous responses
and tampered request fingerprints refuse. Replays record zero fresh inference
tokens/calls/timing and retain original inference usage separately; no replay is
a fresh experimental sample.

## Local transport and verified pin

`capabilities/ollama.py:OllamaLocal` permits explicit loopback endpoints only,
with no proxy, redirect or cloud fallback. The installed server was started on
127.0.0.1:11434 with cloud disabled; this was verified in its startup log.
Metadata is checked before/after inference. This assumes a trusted local runtime,
not cryptographic attestation or atomic identity enforcement against a hostile
local administrator.

The [official listing](https://ollama.com/library/qwen3.8:27b) confirms the model
and Q4_K_M variant. Actual installed values, rather than a public shortened hash:

| Field | Observed value |
| --- | --- |
| Runtime | Ollama 0.40.19 |
| Model | qwen3.8:27b, 27.3B, GGUF, Q4_K_M |
| Digest | aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813 |
| Local file size | 17,741,872,154 bytes |
| Endpoint | http://127.0.0.1:11434/v1 |
| Observed loaded context | 8,192 tokens |
| Loaded size / VRAM, reported by Ollama | 16,725,227,599 / 16,725,227,599 bytes |
| Initial decoding | temperature 0, seed 0, thinking disabled, output cap 512 |
| External API expenditure | $0 |

The complete local metadata includes model defaults/template and their manifest
identity. Native `/api/chat` supplements the compatible `/v1` interface for
explicit context and full backend timing/token measurements; see the official
[compatibility](https://docs.ollama.com/api/openai-compatibility),
[structured-output](https://docs.ollama.com/capabilities/structured-outputs) and
[usage](https://docs.ollama.com/api/usage) contracts.

Pin: [semantic_provider_pin.json](../../experiments/semantic_provider_pin.json).
Do not silently substitute another model/runtime or chase new releases during
S6. This pin establishes engineering feasibility, not model optimality.

## Executed engineering evidence

Twenty-eight focused checks pass: 15 semantic-capability tests, four fake-server
protocol tests and nine actual SQLite substrate tests. They include funded
admission, failed/interrupted work, phase closure/quiescence, persistent purpose
fencing, model drift, exact replay, numeric overflow, malformed Unicode and
untrusted executable-looking payloads. They do not contact the real model.

The bounded real pilot then made two native proposal calls plus one compatible
structured-output call, all through existing governed jobs in a temporary DB.
The source snapshot stayed unchanged. Both native proposals replayed with no
fresh inference, both blocked calls after closure refused, and the ledger
balanced. Raw prompts/responses and 183 machine-wide GPU samples are in
`results/semantic-provider/engineering-pilot.json`.

| Call | Prompt / output tokens | Backend duration | Load duration |
| --- | --- | --- | --- |
| First native, cold | 666 / 285 | 101.213s | 45.538s |
| Second native, warm | 688 / 263 | 3.082s | 0.005s |
| Compatible JSON check | 32 / 20 | Client timing retained separately | Not exposed by that response |

The two prompts differ, so this is not a controlled latency comparison.
GPU samples include other processes and idle power; they are not model-attributed
energy measurements. Logical semantic records occupied 19,101 bytes; temporary
DB/WAL allocation grew from 589,168 to 1,034,128 bytes. These figures are not a
complete lifetime storage/maintenance valuation. Zero API expenditure is not
zero acquisition cost.

## A concrete semantic counterexample

The first model hypothesis required a non-null first value, while an actual
input observation already showed `[null, 10]` accepted. It is a well-formed,
plausible statement contradicted by supplied evidence. The second call also
suggested a uniqueness explanation and asked about null handling. Neither
became a qualified fact or executable skill.

This inspection gives S6 a concrete challenge case, not a model-quality score
or an automatic-contradiction-detection result. Natural-language rules must
not be passed to Python/SQL execution. The next learner must propose typed data
over trusted operations and reject unsupported structure through independent
actual outcomes, including interactions and nulls.

## Next integration work

Implement the S6 learning/qualification/retention loop and strong controls in
[139](139-unfamiliar-capability-development.md). A bounded probe also reproduced
that Activities holds the Store mutex across handler execution and blocks a
different cell in a separate activity. Both jobs eventually complete and spend
two units with a balanced ledger; they do not overlap. Evidence:
`results/main-consolidation/activity-independent-serialization-baseline.json`. Do
not attach a long model call and claim concurrent research without reproducing
and addressing that serialization boundary. Use the existing activity owner;
do not build an independent provider worker/controller to bypass it.
The subsequent opt-in repair and semantic activity adapter are documented in
[142](142-concurrent-staged-activities.md). The baseline above remains a record
of the original default behavior; the complete S6 learning loop is still open.

S5 remains opt-in, Semantic Contracts remains a separate protocol gate,
Plato's Key remains optional, and CCED/harmonic research acquires no automatic
authority or mandatory dependency through this provider.

## Full regression checkpoint

Full unittest discovery passed **980 tests in 303.257s**, exit 0. Existing
socket ResourceWarnings remain. All captured core and test sources were
unchanged; another worker changed the isolated temporal-coordination demo,
which is excluded from this qualification. No references to that fixture were
found in tests/src/tools. Default parity passed 120 cycles, population 3,
digest `d563c22e8301725a`.

Exact scope, hashes and exclusions are recorded in
`results/main-consolidation/semantic-provider-integration.json`. A source archive
preserves the matching snapshot and relevant frozen inputs:
`semantic-provider-source-snapshot.zip`. This is provider/substrate engineering
qualification, not completed S6, S9 or whole Semantic Contracts qualification.
