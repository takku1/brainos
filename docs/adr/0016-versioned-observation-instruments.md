# 0016 Versioned observation instruments

Status: accepted for opt-in doc 127 S5 engineering and a standalone experiment.

## Decision

Use `capabilities/instruments.py:Instruments` as an observation capability
adapter over the existing Runtime, Store, governed jobs and Continuation.
There is no second scheduler, authority service or resource ledger. Trusted
setup supplies immutable, versioned configuration definitions and declared
configuration, observation and per-cycle maintenance resource vectors.

Configuration is a governed internal Store transition. Each observation
captures its definition version and activation epoch before work starts.
Its receipt retains that capture even if configuration changes during work;
attaching whatever is current after completion is forbidden. The adapter
accepts trusted local observation callbacks only, never code from receipts.
It does not change an external host's configuration or claim endpoint fencing.

Observation and maintenance run through existing governed jobs. Operation keys
bind complete inputs, captured configuration and epoch. Configuration changes
use compare-and-swap revalidation at commit. Failures retain reserved attempted
expenditure; no callback executes before funded admission. Maintenance must
be paid before observation in a cycle. Reusing a cycle key does not buy free
observations: every observation has its own priced job. Returning historical
results never dispatches another callback.

Store owns durable definitions and active state. Reopening must match trusted
definitions, owner, target and budget. Owner snapshots verify the captured DB;
they cannot rewind a later configuration or create fresh funding. Runtime
clock values are not relabeled as UTC timestamps. Observation callers supply
explicit UTC metadata or preserve unknowns using the S4 evidence contract.

## Qualification

Check admission, unfunded refusal, failed-attempt accounting, configuration
races, delayed receipts, maintenance replay, continuation and definition
tampering. Keep defaults unchanged. Freeze experiment endpoint/seeds before
execution; compare S1 configuration choice to the pilot-selected best fixed
configuration at matched total resource allowance including switching and
maintenance. A laboratory gain is not a live autonomous-research result.
