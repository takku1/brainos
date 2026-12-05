# 146 Observatory overhaul and live-data audit

Status: backend and JavaScript engineering checks pass; visual acceptance
pending, 2026-12-04. Decision: ADR 0023.

## Scope and ownership

Modernize the actual Observatory and its readouts against src and the current
architecture, including doc 145's distinctions. Preserve the running demo,
frozen fixtures and Claude's behavioral S6 work. No database rebuild, new
controller, framework or population owner is introduced.

This session owns the web assets, `observatory/readouts.py`, `viewers.py`,
`http_api.py`, a pure overview projection, the two snapshot/commit integration
sites in `observatory_server.py`, and their tests. It does not own Framework
execution, Runtime/Scheduler, competence/recovery changes or behavioral S6.
This is an unguarded shared-worktree change, checked with status/diffs and
executed evidence; unrelated writes are excluded from acceptance claims.

## Live observations

Read-only API capture: `results/demo-overhaul/live-20261203-153841/`, cycle
36,884, cyber fixture profile, six scheduled cells. The current training pool
reported balanced, no live holdings and no engine fault. Separate endpoints
were sampled sequentially and may describe adjacent cycles.

| Finding | Evidence and interpretation |
| --- | --- |
| Poll drops cycle deltas | Snapshot burn was all zero, while the health window reported ongoing expenditure; source reconstructs polls with empty training/delivery inputs |
| Stored lifecycle scope differs | Runtime reported six cells but 514 stored records marked active; this does not prove 514 executing cells or authorize deleting history |
| Retained Medium identities | Topics/gains/pressures included identities absent from the scheduled population; do not display them as current participants |
| Incompatible budget scopes | Current pool capacity was 821,386,308 declared FLOPs, while an all-record legacy total exceeded 46 trillion; those totals are not the same resource scope |
| Research is measurement | Framework activities summarize validation probes; no live external research or independently acquired semantic skill is demonstrated by these counts |
| Fixed scenario schedule | The live run still uses baseline/phishing/ddos/ransomware/insider/supply-chain contexts; this is a fixture, not discovered domain breadth |
| GET can launch work | Source `_goal0` starts a probe on a cache-miss GET; observation must remain separate from the explicit operator command |

The process does not attest its loaded code revision. Current files on disk
are not proof that the running Python process loaded them. Fixes are verified
on isolated current-source engines; the live process remains untouched.

## Acceptance and next actions

- Preserve committed cycle facts and source-owner validity across polling.
- Show explicit intentions, activities, jobs and receipts, with empty/unknown
  states and a clear boundary from goal candidates and action allocation.
- Separate current budget pools and participants from historical totals/caches.
- Keep all read endpoints pure, commands explicit, foreign origins refused,
  snapshot queues bounded and client errors visible.
- Rebuild the default overview and navigation around actual state, retaining
  detailed topology, science, telemetry, simulation and operator tools.
- Verify the interface on live-shaped data and an isolated running engine;
  retain precise limitations and avoid implying unqualified mechanisms are live.

## Executed evidence

Focused integration regression: 62 tests passed in 16.308 seconds after the
fixture boundary refactor in doc 147. This includes eight workbench regressions,
HTTP/spec/intention checks, framework adapters, procedural/fixture checkpoint
compatibility, training waves and architecture checks. Six additional Node
behavior tests pass: unknown/malformed projection, historical/current scope,
HTML escaping, history scrubbing, ambiguous commands without retry and bounded
event deduplication. These run against the shipped JavaScript with a DOM fixture,
not an actual browser. Focused Python lint, including the server, passes.

Committed delta retention now rebuilds current owner state after commands so
top-ups are reflected without zeroing the last cycle's spending. GET `/api/goal0`
never starts work; explicit POST remains the command route. Slow SSE clients
retain the latest two snapshots. Foreign browser origins are refused and a
same-origin command is independently exercised. Current pool identity and
lifecycle scope are tested with unrelated historical records present.

The interface adds an overview, work-owner records, source-scoped budgets,
visible command/freshness states and backend-advertised profile choices. Existing
inspectors remain accessible. The feed deduplicates journal sequence IDs with
bounded retained keys. Historical views do not substitute current work records.

Visual acceptance remains pending: browser automation host was unavailable and
the native Windows browser policy blocked inspection. Chrome was launched at
the user's request, but that launch is not proof of successful rendering. No
responsive/accessibility browser qualification is claimed. ResourceWarnings in
the Python test harness remain outside this claim. Backend changes require a
subsequent process restart; this session did not restart or reset the live run.

Final combined regression after the doc 147 foundation repairs: **1,115 tests
OK in 591.957 seconds**, exit 0. This includes the JavaScript behavior wrapper
and architecture checks. It does not remove the visual-acceptance limitation.
