# 0014 Semantic Rev 9 conformance before integration

Status: accepted for standalone qualification; production integration gated.

The owner requested standalone tests, repairs, documentation, then implementation
for `BrainOS_Semantic_Contracts_Rev9.html`. Sections 10 and 11 jointly take
normative precedence; browser calculators and shape fixtures are not evidence.
S3 has passed its focused gate; S4 is held while this dependency is qualified.

Extract JSON Schemas directly from the supplied HTML without executing browser
scripts. Use test-only maintained Draft 2020-12 and RFC 8785 implementations
(`jsonschema`, `rfc8785`), with Node's native JSON serialization as an independent
numeric/Unicode reference. Do not relabel the existing kernel json.dumps digest
as JCS or change historical Store hashes. Keep prototype runtime and adversarial
tests entirely under tests/ until documented gates pass. No new transport,
learned codec, authority store, scheduler or live DB migration is authorized by
the conformance harness itself.

The harness must separate shape validation from trusted registry resolution,
authenticated sender binding, evidence/qualification verification, permits,
commit-time dependency checks and reconciliation. Exercise failed paths before
claiming qualification. Report unimplemented Rev 9 requirements explicitly;
finite tests cannot establish perfect behavior or population safety.

Alternatives: implementing the complete protocol directly in src bypasses the
owner's test-first order; browser booleans cannot verify runtime claims; hand-
written JCS/JSON Schema replacements risk standards incompatibility. Test-only
libraries add install cost but avoid inventing two standards implementations.
No runtime dependency changes occur until the corresponding integration slice
has a design and passing evidence. Revisit on missing conformance capabilities,
schema changes or failed cross-implementation vectors. Owner: lead.
