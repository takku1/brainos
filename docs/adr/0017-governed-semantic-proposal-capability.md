# 0017 Governed semantic proposal capability

Status: accepted for the owner's S6 Q1 decision and opt-in engineering pilot.
This enables S6 infrastructure; it does not qualify the complete S9 hypothesis
or skip the S6–S8 experimental gates.

## Context and decision

The owner explicitly selected local language-model assistance alongside a
structural-only arm: Ollama, provisional `qwen3.8:27b` Q4_K_M, 8192 context,
external API cap $0. Verify the actual checkpoint/runtime before pinning an
experiment. Learned competence must be evaluated with model access removed.

Implement a provider-independent proposal capability under existing
capabilities, governed jobs and Activities. Trusted setup injects a pinned
transport and access/purpose guard. No permanent LLM controller, new authority
store, scheduler or model-owned objective is introduced. Keep runtime
dependencies empty. Native local Ollama requests may supplement the compatible
`/v1` surface to capture full token/time metrics and explicit context settings.

Outputs are bounded untrusted proposal data, never executable code, permits,
evidence qualification or deployment instructions. Trusted downstream grammars
and independent observations qualify any retained concept/procedure. Schema
conformance does not establish claim truth. No returned tool call is executed.

Reserve before inference through governed_job. Interrupted/unknown inference is
not automatically resubmitted. Attempted failures retain the declared cap.
Record conservative ledger reservations/charges separately from actual prompt,
generation, load/inference time, accelerator samples and logical storage bytes.
Zero API cost is not zero compute cost. Timing samples are measurements, not
hard GPU-time fences; a client timeout does not prove server inference stopped.

Persist exact request/configuration/prompt/schema digests, model/runtime pins,
raw responses, usage and unverified provenance in the existing Store. No new
knowledge repository is created. An explicit recorded-response transport permits
deterministic replay; it must never be reported as a fresh inference sample.

Independent evaluation removes semantic handlers from every cell/tool path.
The capability additionally denies calls before any network access or historical
retry when its trusted access guard is closed. Cache arms use explicit retained
data retrieval instead. The full S6 composition must test indirect peer paths;
this capability alone does not qualify that whole composition.

The concrete pilot transport allows loopback only, disables proxy/redirect
fallback and rejects cloud-model routes. Check pinned model/runtime metadata
before and after inference. Local runtime/admin integrity remains a trusted
assumption; registry checks are not cryptographic attestation or an atomic
endpoint identity proof. Revisit if a shared/mutating remote model service is used.

## Alternatives and verification

Structural-only learning remains an experimental arm, not a substitute for the
owner's semantic arm. Direct model answers and an ordinary cache remain strong
controls, not acquired competence claims. An always-on model orchestrator would
obscure the acquired-versus-borrowed distinction and duplicate existing owners.
An external API is excluded by the owner's current $0 limit.

Check unfunded/disabled refusal, bounded outputs, schema failures, provenance,
model drift, failed/interrupted attempts, replay identity, prompt injection as
data, and absence of network calls during evaluation. Pin the model only after
a small recorded structured-output/resource pilot. Freeze S6's architecture,
controls and evaluation isolation before matched inference experiments.
