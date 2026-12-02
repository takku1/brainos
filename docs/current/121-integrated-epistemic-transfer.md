# Integrated observation, research and retention pilot

Status: executed engineering pilot, 2026-12-02. Uses the solve-this workflow.
Responds to the AEOD review following [120](120-aeod-standalone-engineering-check.md).
The original objective remains autonomous discovery and economical cumulative
competence, not merely passing a fixture. This pilot is a subordinate step.

## Protocol and actual boundaries

`demo/epistemic_transfer.py` runs five isolated real SQLite cases with
different table names. Its purpose is to accept valid/nullable references
and reject a missing-parent insertion. Actual SQL receipts reveal a declared
relation that is not enforced on this SQLite build's default connection.
That observation triggers a supplied question template. A research operation
extracts candidate ON/OFF settings from a captured official document; a trial
then tests real SQL behavior on a fresh connection. Document text is never
executed as SQL. Only trusted, bounded laboratory primitives may run.

All observations, document research, trials, retention and retrieval run
through existing Runtime/PrimitiveExecutor governance on temporary stores.
The artifact records source digest, SQLite version, setting and narrow scope;
reuse requires matching source/version and renewed local qualification.
Every valid, missing-parent and NULL trial uses a rolled-back savepoint.
Every case uses a new connection: enforcement must be configured again.

The pilot does not search the web autonomously: this session retrieved one
operator-selected official page, and the learner reads the snapshot. The
question template, setting vocabulary, task purpose, SQL grammar and
qualification cases are engineered. There is no LLM, new learned ontology,
multi-node research policy or independently discovered security domain.

Three arms receive the same source, tasks and primitive costs:

- Repeat research: acquire and qualify the workflow for every case.
- Retained relation: retain the setting and its applicability, then retrieve
  and requalify it on subsequent renamed schemas.
- Workflow cache: exactly the same simple retained workflow, without claiming
  a conceptual abstraction. This deliberately exposes the adequacy of caching.

The last two labels execute identical policies. Their tie is by construction;
this pilot cannot estimate an abstraction effect. The raw-control lesson in
doc 120 is preserved rather than bypassed by a weak baseline.

## Executed result

Source: [SQLite foreign-key documentation](https://www.sqlite.org/foreignkeys.html),
retrieved during this session into `results/epistemic-transfer/foreignkeys.html`.
Snapshot size: 48,034 bytes. SHA-256:
`cf9c6701a2bcc3b6407900c46d83c81818adb6467cd8fe11f8edfe9b93229041`.
Runtime SQLite version: 3.49.1. No fresh qualification seeds were consumed.

| Arm | All five cases qualified | Total declared units | Later four cases |
| --- | --- | --- | --- |
| Repeat research | yes | 85 | 68 |
| Retained relation | yes | 43 | 24 |
| Workflow cache | yes | 43 | 24 |

The first retained case costs more because acquisition plus artifact retention
is charged. Later cases avoid repeated document processing and candidate
search but still pay observation, retrieval and local qualification.
The resulting 42-unit reduction is conditional on the declared cost model.
Small document inputs can make retention lose; no positive verdict is forced
by the runner. Unqualified documents cannot certify a procedure.

**Supported at this restricted scope:** retaining a qualified workflow can
reduce proxy cost across renamed cases. **Not demonstrated:** concepts beat
caching, cross-platform relational transfer, autonomous semantic questions,
H1-H6 broadly, or cumulative organizational intelligence.

These are declared proxy units: observe=2, trial=3, retain=2, retrieve=1,
research=ceil(source bytes/4096). Parsing/decision work is represented by
these fixed operation prices, not measured CPU instructions or wall time.
Retrieval is charged every reuse. Artifact retention is charged once, with
no elapsed-time storage rent. Initial network snapshot acquisition is outside
the run and shared across arms; its physical cost is not quantified. Thus
the result is not a complete real-world resource-economics certification.

## Checks and reproduction

```powershell
curl.exe -L --fail https://www.sqlite.org/foreignkeys.html -o results/epistemic-transfer/foreignkeys.html
.\.venv\Scripts\python.exe demo/epistemic_transfer.py --source results/epistemic-transfer/foreignkeys.html --out results/epistemic-transfer/report.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_epistemic_transfer.py -q
```

Create the output directory first. Future network fetches may change the
source digest and measured proxy cost; retain the captured bytes to reproduce
this result. The report includes real observation logs, question/evidence
links, artifact lineage, operation receipts, arm costs and conservation audits.
Unit tests use a labeled document stub and never require network access.

Final focused execution: **4 tests passed**, zero failures/errors, 0.229 seconds.

Checks cover paid observation/research/transfer, the caching control, rejecting
an ineffective source suggestion, connection-local reapplication, and charging
initial retention before measuring its later benefit. No live database,
process or population was changed.

## AEOD revision 3 and remaining investigation

`docs/discoverymath.md` now distinguishes gross purpose utility from net
economic utility and uses net differences for split/merge with transition
costs included once. Its belief-update and environmental equations use the
post-action observation configuration. Six interpretation conventions from
doc 120 are explicit, including path viability, mode-dependent stability,
evidence dependence and the separation of capability from authority.
The revision remains proposed mathematics, not a replacement architecture.

Next discriminating work: keep this real-observation/receipt path, introduce
multiple unfamiliar mechanisms and independent versioned sources, replace the
question template with a governed semantic proposal capability, and test
whether generated questions improve later unsupplied tasks. Compare against
source caching and supplied-workflow controls at matched total cost, including
semantic-model access. Use hidden assessment cases beyond simple renaming.
Test stale/applicability-invalid artifacts and alternate authorized purposes.
Only demonstrated recurring competence should motivate organizational trials.

The general objective is unresolved. This checkpoint retains a working
integrated baseline, its measured benefit and the simpler explanation of
that benefit, so the next experiment must show more than caching.
