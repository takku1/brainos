# Procedural specialization and bounded concurrent learning

Implemented engineering change, 2026-12-02. Decision:
[ADR 0010](../adr/0010-procedural-cyber-and-training-waves.md).
This document distinguishes delivered mechanics from research hypotheses.

## Diagnosis from the repo

The original live cyber environment in `demo/cyber_env.py` selects six
named campaigns, with a two-factor risk function. `cyber.py` then describes
learned masks through two predefined focus pairs. That description was
post-hoc rather than a training role, but still excluded other attention
patterns. The task learner also filtered primitive choices by campaign
names, preventing unknown contexts from exploring anything but ticketing.

The relevant project guidance is consistent:

- [73](73-emergent-organization-cyber.md): supply phenomena and primitive
  actions; use human professions only for comparisons or descriptions.
- [66](66-separability-fixture-results.md): training opportunity and
  interference explain measured differentiation. Masking alone can hurt.
- [75](75-evidence-cyber1a-emergence.md): organization recovered designed
  structure, but technique labels were supplied and the developmental arm
  spent more compute. This does not establish open-ended discovery.
- [90](90-responsibility-routing.md): reuse the existing domain-free router
  to allocate training from measured competence; do not assign cell roles.
- [99](99-discovery-competence-mentored-fission.md) and
  [100](100-evidence-doc99-d0-d1.md): supplied tasks may coexist with inquiry;
  source acquisition remains a limitation. More contexts alone do not solve it.
- [01](01-architecture.md), [107](107-brainos3-architectural-audit.md) and
  ADR 0008: Forest owns live TinyNets. Companion Cells and the separate Estate
  learner are not interchangeable copies of the organism's neural weights.

## External research and engineering reasoning

[POET](https://arxiv.org/abs/1901.01753) jointly generates challenges and
optimizes their solutions, with transfer between challenges. It motivates
moving beyond a manually enumerated problem list. Our change implements
procedural exposure and recurrence, not POET's coevolution or transfer policy.

[Enhanced POET](https://proceedings.mlr.press/v119/wang20l.html) identifies
limited environment representations and the measurement of continuing
innovation as separate obstacles. Our inference: replacing six names with
random names is insufficient. The underlying projections, mixtures and
couplings must vary, and broader discovery still needs outcome evaluation.

[Python 3.12 futures](https://docs.python.org/3.12/library/concurrent.futures.html)
provide isolated callable execution and orderly worker shutdown. Processes
bypass the GIL but require serializable payloads and an importable main
module. Threads support overlapping computation without establishing CPU
acceleration for this pure-Python payload. Workers never wait on other
futures; the owner alone collects results.

[Ray's pending-task guidance](https://docs.ray.io/en/latest/ray-core/patterns/limit-pending-tasks.html)
explains why a worker limit alone does not bound a growing submission queue.
Our stdlib implementation bounds pending candidates to the worker count;
no Ray dependency or donor implementation was added.

## Delivered behavior

New measured cyber runs use `ProceduralCyber`. Every 24 cycles a block
either introduces an anonymous context or, every fourth block, revisits
one already introduced. Contexts vary sparse/dense random projections,
nonlinear response amplitudes, input shifts and cross-channel coupling.
Generation is deterministic and reconstructible from the context handle.
Training inherits the sealed qualification seeds and disjoint train/probe
split. The rolling list holds at most 32 contexts; it is a working set,
not a ceiling on the contexts that can be generated over a run.

Cells receive telemetry and training outcomes. They do not receive latent
projection parameters or a profession label. Context handles are supplied
task boundaries used by the existing competence router: the system still
does not discover those boundaries from a continuous raw stream.

Attention descriptions now list any measured combination of input channels,
including wider masks, rather than one of two pairs. Flat masks and equal
competence remain blank. This is a descriptive threshold, not a reward or
a success criterion. Unknown procedural contexts explore all unlocked
primitive tasks through existing outcome learning. Primitive actions, costs,
connector permissions and high-risk unlocks remain engineering contracts.

The measured live cyber default uses two training workers. The Forest's
existing selector/router determines eligible trainees. With only one
eligible trainee there is only one learning task. No artificial work is
created to fill the pool. For each wave:

1. The owner computes residuals and held-probe messages against the same
   live peer versions, charges message inference and reserves training costs.
2. Workers train private TinyNet copies. They receive no Store, authority,
   budgets, edges, callbacks into the owner or live neural objects.
3. The owner collects in submission order, charges each attempt, tests finite
   held-probe loss, checks promotion authority and installs accepted weights.
4. Failed or rejected work remains charged; unsubmitted reservations are
   released. Submitted siblings settle before a worker error propagates.
5. Allocation evidence is recorded and the next bounded wave can start.

This removes within-wave dependence on worker completion order. Later waves
can observe earlier wave commits, so worker count is part of the experiment
configuration. With edges, sequential and wave training are different
algorithms; only the no-edge equivalence is asserted by regression tests.

Old per-context competence, visits and pending router moves expire from
the rolling working set; network weights and bounded developmental memory
remain. Edge stale-message evidence is keyed by edge identity and is not
expired as context history. Logs and historical checkpoint artifacts are
not reinterpreted as current competence.

## Operation and migration

```powershell
py demo/cyber_server.py --cyber-mode procedural --training-workers 2
py demo/cyber_server.py --development legacy --cyber-mode fixture --training-workers 1
py -m unittest discover -s tests -p test_open_cyber.py -v
```

The normal launcher still resumes `latest` if present. New checkpoints
record both modes; old checkpoints restore the fixed fixture and sequential
semantics. CLI arguments do not silently reinterpret a saved population.
To start the new default from a resumed historical run, choose **Fresh pop**
in a measured run. The control API also accepts explicit `cyber_mode` and
`training_workers` on `fresh`. Mode and worker count are visible in snapshot
`config`; the SOC scenario identifies procedural contexts.

The old `CyberSeasons` class and named campaigns remain available for frozen
experiments and explicit fixture/legacy comparisons. Domain-free environments
and experiments retain sequential defaults. No live process is restarted or
historical store edited by this change.

## Verification and remaining research

`tests/test_open_cyber.py` checks deterministic novel contexts, recurrence,
seed sealing, unrestricted attention combinations, primitive exploration,
actual two-thread overlap, private-object isolation, no-edge equivalence,
connected-wave order invariance, budget refusal, failed-worker accounting,
partial submission cleanup, context expiry and checkpoint mode restoration.
Existing cyber, framework and measured-development integrations also run.

These are engineering checks, not a positive emergence result. The simulator
still has four channels and a scalar prediction target; it does not supply
the full persistent estate or action consequences specified in doc 73.
Discovery still uses its separate Estate and taught/inquiry mix. A future
scientific comparison must match total training, communication, measurement
and development compute; include a competent generalist and fixed/random
organization controls; test unseen mechanisms and retention; and measure
operational benefit, false differentiation and discovery beyond supplied
task boundaries. Thread speedup, preemption, distributed execution, durable
recovery of an in-flight wave and exactly-once external actions are not claimed.
