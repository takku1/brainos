# Cyber Ecosystem Demo (doc 61; was 50)

## Identity

The demo is now a **cybersecurity ecosystem built on the BrainOS
framework**: a developmental security operations center (SOC).
`src/` is unchanged by this work and remains the pure framework;
everything scenario-specific lives in `demo/`.

| BrainOS framework (src) | Cyber ecosystem (demo) |
| --- | --- |
| cells (TinyNet) | sensors / defender agents |
| edges | intel-sharing / corroboration links |
| seasons-style regimes | attack campaigns (cyber_env) |
| held-probe MSE | detection error |
| budgets / authority / journal | governed response spend, audit |
| Goal-0 sequential (goal0_seq) | incident-cause diagnosis probe |

## Startup: one founder, self-division

Launched populations start with **1 node** (`--nets 1` default).
Division is demo-side (`demo/division.py`, `DivisionController`):
src Forest has no spawn mechanism (its growth flag only widens
hidden units), and the UI says so. A parent divides only on
measured evidence — trained slots + finite probe error plus
specialization pressure (per-regime competence spread or input-gain
focus) — with cooldown and a population cap (8). Children inherit
parent weights with a small deterministic perturbation, are
registered in every Forest registry, are journaled as
`operator-division`, show in the CYBER lineage panel, and survive
checkpoint save/restore. No evidence, no division.

## Scenario data

`demo/cyber_env.py` (`CyberSeasons`, Seasons duck-type): campaigns
baseline / phishing / ddos / ransomware / insider / supply-chain
rotate which telemetry signal family pays (auth, traffic, entropy,
lateral movement). QUAL seeds stay sealed. `demo/cyber.py` is the
SOC translation layer: threat level, detection score, incident /
contained / compromised estimates, sensor table, playbook, SOC
faults. Estimates are labelled demo translations of measured probe
error — not real-world detection claims.

## Telemetry (what's going on / what's wrong)

`demo/telemetry.py`: per-cycle ring-buffer records (kernel audit,
store/effects/journal, per-net/edge distributions, burn, intent,
science), deterministic diagnostics (starving, frozen learning,
budget imbalance, pending effects, non-finite probes, concentration,
divergence waste, reserves, intent deficit, MSE regression), src
coverage map (live / partial / probe / not-wired — honest), and an
async governed Goal-0 probe (temp store, synthetic 500s seeds only;
first run ~1 min, polled via `/api/goal0`). Endpoints:
`/api/telemetry`, `/api/telemetry/history`,
`/api/telemetry/export?format=jsonl|csv|json`, `/api/diagnostics`,
`/api/coverage`, `/api/goal0`. Views: CYBER SOC (default),
TELEMETRY, SCIENCE, FOREST, CIRCUIT, CELL, INTENT.

## Ecosystem operations (full repertoire)

Development is not limited to create/divide/prune/replace/compete:
`demo/devops.py` registers a full ecology — create, divide, prune,
replace, compete, merge, suspend, reactivate, retire, teach,
cooperate, acquire-information, expand, specialize, reorganize,
defer — each with a stated evidence trigger, quorum requirement,
and reversibility, all journaled as `operator-devop-*`. One op per
evaluation window, chosen by evidence (removing waste before
growing, using existing nodes before creating new ones, measuring
when value is unknown rather than guessing). Prune/suspend also
clean the routing tables (`regime_probe`, probe/rho/slots) so no
ghost node can be deployed — a failure the tests now pin.

## Learning to do tasks (demo layer)

Deployment vision: installed on a business server, the agent should
progress from detecting to *doing*. `demo/tasks.py` implements that
as a demo: task catalogue (triage, credential reset, throttling,
endpoint isolation, backup verification, vendor pinning/segmentation,
ticketing), per-task skill (EMA of governed execution outcomes),
UCB selection per campaign, and high-risk capabilities that unlock
only on proven skill. Every execution runs under an Authority
permit + Budgets hold/charge and is journaled (`task-executed` /
`task-blocked`); budget audit stays balanced. Connectors: simulated
estate by default (deterministic); `RealConnector` **refuses** until
a real target is explicitly configured, and even then performs no
action in the demo — a real integration is future, operator-approved
work, never faked here. This remains a demo, not a deployed agent.

## Run

```
py demo/cyber_server.py        # port 8078, cyber + 1 founder
py demo/observatory_server.py  # port 8077, same defaults now
```

## Data cleanup (2026-12-01)

Removed: `demo/.observatory/` (547 MB live DB + checkpoints) and
`demo/.observatory-backup-20261130-221720/` (33 MB), plus all
`__pycache__/` trees. Fresh state is created on next launch; the
tracked checkpoint files show as deleted in git until committed.
Kept deliberately: `results/` (experiment evidence cited by docs).
