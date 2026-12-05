# 152 Developmental Reentrant Cognitive Field

Date: 2026-12-05. Status: **proposed research synthesis; deferred experiments**.
Decision: [ADR 0029](../adr/0029-drcf-as-a-deferred-research-framework.md).

## Definition and boundaries

DRCF investigates how independently developing cognitive systems exchange,
integrate and reinterpret information through recurrent interactions, forming
persistent collective states that influence subsequent local cognition and
organization. Plato's Key is its representational interoperability mechanism.
The field is logical collective state; the name does not imply a physical field,
subjective consciousness or an experimentally established architecture.

Five functional dimensions interact: local cognition, representational
interoperability, collective dynamics, persistent identity and developmental
organization. These are not five new software owners. A collective state must
arise from participants and alter their later behavior without requiring a
permanently designated central intelligence. A centralized executive remains
a useful control, but implementing one would not establish this hypothesis.

The overtone metaphor means a macroscopic mode of a coupled dynamical system.
Literal oscillations are optional hypotheses, with no presumption of value.
The negative averaged-hub and oscillator results in docs 136-138 stand; DRCF
does not rename those implementations or reopen their closed direction.

## Proposed mathematical contract

For cell i, local state z_i(t) belongs to R^{d_i}; widths may differ. Local
parameters, memory, observations and commitments remain independently owned.
Contextual contributions are m_i(t) = E_i(z_i(t), c_t). E_i and D_i may use
different spaces for different concepts or activities; no universal latent
coordinate system is required.

Let Psi_t = {psi_t^(1), ..., psi_t^(K_t)} denote active cognitive contexts:

```text
Psi_(t+1) = F_phi_t(Psi_t, {a_i,t m_i,t}, M_t)
r_i,t     = D_i(Psi_t, z_i,t, c_t)
z_i,t+1   = f_theta_i(z_i,t, o_i,t, r_i,t)

O_t       = (N_t, A_t, Theta_t, E_t, D_t)
O_(t+1)   = Development(O_t, H_t, qualified_operation_t)
```

Here N is population, A the communication graph, a contextual participation,
M retained memory and H developmental evidence. F describes collective
evolution, not necessarily a single executable model or owner. Updates need
causal ordering and provenance; the notation does not require lockstep ticks.
These equations specify neither a complete learning algorithm nor stability.

Contexts must preserve relational hypotheses, competing evidence, uncertainty,
scope and dependencies rather than merely average activations. For example,
an unfamiliar privileged login, internal service access and a critical process
dependency together justify a possible-compromise hypothesis. Account,
network and operations participants receive different investigation questions.
New evidence must be able to revise the shared hypothesis and local decisions.
Translation alone does not implement this relational reasoning.

## Identity and development

| Timescale | Functional continuity | Existing anchors |
| --- | --- | --- |
| Fast operational | Attention, hypotheses, current coordination | Activities, local state, scoped messages |
| Medium cognitive | World models, strategies, semantic relationships | Typed knowledge, competence and semantic contracts |
| Slow developmental | History, commitments, self-model, inherited competence | DevelopmentalMemory, lineage and retained owner records |

These are research mappings, not a claim that current persistence implements
collective identity. A functional self-model must predict demonstrated ability,
ignorance, dependencies and unmet responsibilities; a generated self-description
is insufficient. Purpose stays externally authorized. Derived objectives and
strategies can evolve within that authority (docs 145, 151).

A possible trajectory is founder cognition, useful differentiation,
interoperability, recurrent collective cognition, then overlapping multiscale
communities. It is not a mandatory ladder. Remaining one cell is valid when
division offers no net benefit. Successor replacement must preserve qualified
commitments and competence through existing inheritance and authority checks.

## Value and experimental design

Use V_H = E[J_H(integrated) - J_H(control)], where J is independent
purpose-related utility minus fully accounted resource costs over horizon H.
Equal resource ceilings do not require identical spend. Include local compute,
translation, communication, memory, verification and coordination, including
failed trials, retries and development. Keep physical units separate; a scalar
J requires preregistered conversions into utility units. Unknown cost is unknown,
never zero. Coherence, communication volume and synchronization are diagnostics,
not optimization targets or evidence of correctness.

| Arm | Architecture |
| --- | --- |
| A | Independent cells, no communication |
| B | Direct peer communication |
| C | Shared memory and ordinary routing |
| D | Fixed global workspace |
| E | Fixed workspace with Plato's Key translation |
| F | Adaptive recurrent collective workspace |
| G | Full developmental recurrent architecture |
| H | Compute-matched monolithic neural network |

After prerequisites, freeze independent held-out tasks requiring complementary
observations, temporal integration, changing responsibilities and unseen
combinations. Include tasks without cross-cell dependencies, where conserving
communication should win. Pair task/seed, initial information, horizon,
authority, resource ceilings and scoring across arms; record configuration,
training and fitting costs, all failures and per-case traces. Freeze stopping
rules, sample size, uncertainty method, adverse-case limits and promotion
thresholds before running. Repeated measurements within a lifetime are not
independent trials. No confirmatory run has been performed for DRCF.

Intervene on feedback, shuffle translations, remove cells, introduce qualified
successors, inject contradictions and correlated falsehoods, remove dependencies,
and add unfamiliar responsibilities. Check persistence beyond the stimulus,
revision under evidence, and preservation of useful state across replacement.
Compare predictive and interventional value against cheaper local-state
summaries. A task score improvement alone neither measures Hoel's effective
information nor proves novel causal power or subjective consciousness.

`tools/drcf_compare.py` is an offline arithmetic and matching checker for paired
receipts. It reports per-pair and mean net utility differences without declaring
qualification. Receipt budgets and costs must already be converted using the
same frozen scalar cost model. It cannot establish measurement provenance or
physical compute matching. Its JSON schema is illustrated in its module docstring.

## Ownership and sequencing

| Existing mechanism | Potential contribution; qualification still required |
| --- | --- |
| Forest | Local adaptive neural competence |
| Medium / Exchange | Bounded projection / durable transport and lineage |
| Plato's Key / semantic contracts | Contextual translation / compatibility and validation |
| Activities | Concurrent commitments and objective references |
| Directory | Contextual consultation evidence |
| H2 collective computation | Complementary distributed reasoning evidence |
| H4 / Dark Cells / DevelopmentalMemory | Retention and recall of useful arrangements |
| Developmental operations | Qualified structural change |
| Kernel / Regulator | Trusted admission, arbitration and resource constraints |

O1-O4 (docs 149, 151) remains the delivery priority. Before implementing F/G,
establish independently learned local competence, actual recurrent read/write
paths, version-valid translation, recoverable context lifecycles and complete
cost receipts through existing owners. Future context ownership, learning,
stability, retention, overlapping-community arbitration and successor semantics
remain open design questions. Add no central mind, second population registry,
new scheduler or parallel knowledge ledger. Rollback of this framing is removal
of offline tooling and links; no persisted runtime data changes.

## Scientific foundations and limits

- [VanRullen and Kanai (2021)](https://pubmed.ncbi.nlm.nih.gov/34001376/)
  propose a global latent workspace using translation between specialist latent
  spaces. This is relevant prior art for interoperability, not evidence that
  BrainOS implements or qualifies a global workspace.
- [Global workspace agent (2024)](https://www.frontiersin.org/journals/computational-neuroscience/articles/10.3389/fncom.2024.1352685/full)
  provides a task-specific comparison with a recurrent baseline under varying
  memory capacities. Its results motivate resource-sensitive controls rather
  than a universal workspace advantage.
- [Hoel, Albantakis and Tononi (2013)](https://doi.org/10.1073/pnas.1314922110)
  study effective information at different descriptive scales. Our proposed
  utility difference is a distinct operational measure.
- [Adversarial theory test (2025)](https://www.nature.com/articles/s41586-025-08888-1)
  involved 256 human participants and challenged predictions of both GNWT and
  IIT. Borrowing recurrent integration mechanisms does not settle consciousness.

Reentry, metastability, differentiated integration, predictive exchange and
dynamical systems offer candidate mechanisms. Their combination, developmental
trajectory and mathematics here are a BrainOS hypothesis, not a scientific result.

## Engineering verification of this framing

2026-12-05: four `test_drcf_compare.py` tests pass; a CLI smoke receipt reports
the expected -1 net utility difference; Ruff passes for the tool and tests.
The nine architecture checks have eight passes and one existing classification
failure: live-reachable `brainos.cognition.objectives` is still marked
`integration-candidate`. Source modules, inventory, architecture checker and
frozen evidence are unchanged by this framing. `git diff --check` passes.
No full runtime regression or DRCF scientific evaluation was performed.
