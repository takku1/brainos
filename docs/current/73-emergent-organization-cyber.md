# Emergent Organization in the Cyber Ecosystem (doc 73)

Status: DESIGN (application track; extends doc 61, plugs into
doc 71). No code yet. `src/` stays domain-free; everything cyber
lives in `demo/`.

## Principle

BrainOS is not a cybersecurity AI with a brain-inspired
architecture. It is a developmental intelligence that learns
cybersecurity and, by learning it, discovers how to organize
itself. Humans spent decades decomposing security into domains
(identity, vulnerability management, threat intelligence,
incident response, governance…). The demo should let the organism
go through its own version of that process. **We define the
physics of its universe, not its profession.**

| We provide | BrainOS discovers |
|---|---|
| Authorized purpose (protect the estate) | Supporting objectives |
| Network, identity and endpoint observations | Meaningful patterns |
| Environmental behaviour (assets, attackers, failures) | Threat concepts |
| Permissible primitive actions with costs | Operational strategies |
| Outcome feedback (impact, dwell time, false-alarm cost) | Effective practices |
| Finite compute | Resource distribution |
| Learning, communication, structural plasticity | Specialized capabilities, relationships, organization |

## The human domain map is a reference, never a target

The human cybersecurity taxonomy (e.g. the principal's domain map)
is used in exactly two places: as a **post-hoc description** ("a
human would call this cluster identity and access management") and
as a **comparison baseline arm** (an organization assigned from
the taxonomy; see Evaluation). It is never a training label, a
reward, a cell role, or a success criterion. Resemblance earns
nothing; outcomes per unit of compute earn everything. Where the
organism's map diverges from the human one (say, vulnerability
management and threat intelligence sharing infrastructure, or
identity and insider detection sharing one representation), the
divergence is a finding to report, not an error.

Some human domains (regulatory governance, compliance) exist
because of external institutions. They cannot emerge unless the
environment supplies those requirements, and should not be
expected to.

## Why the current environment cannot produce this

The cyber fixture is six regimes × four features × one scalar risk
target (`demo/cyber_env.py`). That is enough to test
differentiation (docs 65, 66) but it is six flashcards: no
persistent entities, no relationships, no actions with
consequences, no partial observability. No discipline can emerge
from it because no phenomenon in it needs one.

## Cyber-1 environment specification

Phenomena, not departments. The generator has latent shared
mechanisms so that organization CAN pay, and an evaluator-only
ground-truth map of those mechanisms.

- **Estate (persistent state):** assets with criticality and
  software inventory; identities with privileges and group
  membership; a permission graph; network segments and reachable
  paths; controls (MFA, EDR, segmentation) that can be on or off.
- **Vulnerabilities:** disclosed over time, with exploitability,
  patch availability and a patch lifecycle that has cost and
  downtime.
- **Adversary process:** multi-stage campaigns walking a
  kill-chain graph (access → persistence → privilege → lateral
  movement → impact). Techniques share latent mechanisms
  (credential abuse appears in phishing, insider activity and
  lateral movement), adapt to defenses, and new techniques appear
  over time.
- **Observations (partial, noisy, delayed):** authentication logs,
  network flows, endpoint events, scan results. Ground truth is
  never observed directly; confirmations arrive late and
  incompletely (an incident is confirmed only after impact or
  investigation).
- **Primitive actions:** observe/query a source, isolate a host,
  reset a credential, patch, block a path, escalate, do nothing.
  Each has compute cost, operational cost and collateral damage
  (isolating a critical server hurts the business).
- **Outcomes:** business impact, dwell time, false-positive cost,
  recovery time. Recovery mechanisms exist (restore, rebuild,
  re-credential) and are themselves costly.
- **Non-stationarity:** the estate changes (new assets,
  departures), techniques drift, controls degrade.

Staging, each with its own prereg:
1. **Cyber-1a** entities + partial observability + multi-stage
   campaigns; prediction and detection only.
2. **Cyber-1b** actions with consequences and recovery.
3. **Cyber-1c** non-stationarity: new techniques, changing estate.

## Evaluation: how we would know it worked

Positive controls first (doc 66's lesson): each stage must contain
regions where specialization demonstrably pays and regions where
it does not, or no emergence claim can be built on it.

Arms at matched compute: competent monolith; an organization
assigned from the human taxonomy (fixed roles); random
organization; the developmental organism.

Primary outcome: operational outcomes (impact, dwell, false-alarm
cost) per unit of compute. Explanatory measures, never rewards:

- **Functional domains:** cluster cells by competence, attention
  (gain masks) and activation over phenomena; compare the
  clustering with the evaluator-only latent mechanism map
  (adjusted mutual information). The human taxonomy comparison is
  descriptive only.
- **Specialization with interconnection:** differentiation index
  plus measured edge use between clusters.
- **Reuse:** knowledge-substrate hits, shared primitives (needs
  doc 71 Track D), inheritance savings.
- **New objectives:** objectives formed from acquired
  understanding (Goal-0 formation, doc 56).
- **Reorganization under change:** structural operations after a
  Cyber-1c shift, and recovery of outcomes.

Failure conditions: the monolith or the assigned taxonomy matches
or beats the organism per flop; clusters do not track latent
mechanisms better than chance; organization does not change when
the environment does.

## Three graphs in the observatory

The observatory should eventually show three overlapping but
distinct graphs, so nobody assumes each box in a human domain map
is one cell:

| Graph | Nodes / edges | Measured from | Status |
|---|---|---|---|
| Cellular | Cells; communication edges | Forest registry, edge deliveries | Exists |
| Intent | Purpose → objectives → selected actions; who selected them | Per-cell operational record (doc 72), commitments (doc 60) | Node-level record in progress (doc 72) |
| Conceptual | Concepts; relations (part-of, causes, co-occurs) | Knowledge substrate entries (doc 70) and, later, shared primitives (doc 71 D) | Not built; needs a representation that holds concepts |

A cell can hold several concepts; a concept can be spread across
cells; an intent can recruit many cells for a while. Every edge in
every graph must trace to a measurement; nothing is drawn from
narration.

## Dependencies (doc 71)

- A1 developmental selector: so structural responses compete
  instead of firing by fixed priority.
- B0–B2 recurrence and memory: partial observability and
  multi-stage campaigns need state across time.
- C2 transactive memory: knowing which cell already understands a
  phenomenon.
- D0 compositional representation: shared mechanisms can only be
  extracted as reusable structure if the substrate can hold it.

Cyber-1a can start before these land (prediction-only), and is
itself the testbed that tells us whether they matter.
