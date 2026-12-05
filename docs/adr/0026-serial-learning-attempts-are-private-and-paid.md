# ADR 0026: Serial learning attempts are private and paid

Status: accepted, 2026-12-05.

## Context

The live audit for doc 147 exposed a serial Forest failure boundary. A slot
trains its live net before promotion authority checks. Its outer Store
transaction also rolls back attempted charges when a computation error escapes.
These contradict existing authority and cost-conservation requirements.

## Decision

Use a private candidate for serial training, as for worker waves. Admission and
the started marker must commit before computation begins. Attempted work settles
before qualification or promotion. Authorize owner publication and keep spent
work on rejection, computation failure, evaluation failure or publication failure.
Remove the encompassing slot transaction; retain a short publication transaction
and restore the live model if publication fails. Normal training mathematics,
selection and resource units remain unchanged.

This repairs the existing contract rather than adding an execution owner. It is
not completion of ADR 0021 S2/S3, autonomous inquiry or specialization selection.

## Alternatives and validation

Keeping the batch transaction hides durable admission until work has already
run. Catching only authority refusal would leave other failure/refund paths.
Reserving inside the same outer transaction would not repair crash evidence.

Reproduce denied promotion, post-computation failure, and work occurring on the
live object before durable admission. Verify paid rejection/failure, unchanged
models, balanced ledgers, deterministic normal behavior and recovery. Publication
and candidate copying overhead must be included in subsequent performance work;
no speedup is claimed.
