# Per-Cell Operational Record (doc 72)

Implements doc 58 §3 in core and wires it through the observatory.
Engineering change, not an experiment: no seeds, no verdicts.

## Problem

The observatory showed "intent link: UNKNOWN" on every node outside
the intent environment, and the cyber SOC table said "not yet formed
(blank node)" for a node's goal. Both hid something that is always
known (what the node is working toward) behind something that often
is not (what it measurably contributes). Doc 58 already said
"unknown contribution never implies unknown activity"; the interface
broke that rule.

## Vocabulary (doc 58, now enforced)

| Term | Meaning | Where it comes from |
| --- | --- | --- |
| Purpose | Why the organism exists | Environment (cyber: protect the simulated estate) |
| Objective | The outcome a cell is working toward | Its training loss on the stream it is fed: what the code optimises |
| Intent | A *self-selected* objective | Only when the cell chose its own course (`selected_by="cell"`) |
| Action | The operation executing now, and who chose it | Live status: train, wait, consult, hold |
| Contribution | Measured marginal value to the purpose | A named instrument, or an explicit "not measured" |

**Why "objective" and not "intent".** In agent theory a goal or
desire is an outcome sought, and an intention is a course of action
the agent has *committed to* (Bratman 1987; Rao & Georgeff 1995).
Forest cells do not commit to anything: the scheduler allocates
their slots by ranking (doc 58 §2). Calling their objective an intent
would claim self-direction the code does not have. The record shows
`intent = null` and `selected_by = "scheduler"` until a cell actually
chooses; Goal-0's governed loop is the first place that will be true.

**Operator intent vs cell intent.** Doc 21's "intent" (a declared
outcome with targets and budget, set by an operator) is a purpose for
the organism, not a cell's intent. When one is active, each cell's
objective becomes "serve the operator objective: …" and contribution
is measured as deployment share.

## Contribution instruments

Three states, describing the instrument, never the cell:

- **measured**: a reading exists. Outside an operator objective, the
  instrument is per-season competence: a cell "leads" a season when
  its held-probe error is the population minimum and at least 5%
  below the runner-up. Ties lead nobody (redundancy is not a niche).
  A cell that leads nothing is *measured as redundant*, not unknown.
- **not yet measured**: the instrument exists but has no reading for
  this cell (operator objective active, cell never deployed).
- **not measured**: no instrument has run (science readout pending).

Deployment share is correlation, not causal contribution; the record
says so in its `basis` field.

## Code

| File | Role |
| --- | --- |
| `src/brainos/ecology/operational.py` | Domain-free core: `record()` (refuses a missing action, an unknown contribution state, an unknown selector), `competence_leads()`, `contribution_from_competence()`, `contribution_from_share()` |
| `demo/operational.py` | Observatory wording: per-environment purpose, cyber objective phrasing ("detect the phishing campaign (initial access — credential phishing)"), status descriptions |
| `demo/observatory/readouts.py` | Attaches `operational` to every snapshot net, every environment |
| `demo/cyber.py` | SOC sensor `goal` is now the objective; adds `contribution` |
| `demo/observatory.html` (now `demo/web/js/panels.js`) | CELL panel "WHAT THIS CELL IS DOING" block replaces "intent link"; SOC table gains objective / actions / contribution columns |
| `tests/test_operational.py` | Core rules, demo wording, and an HTTP end-to-end check on cyber and intent environments |

## Limits

- Objectives are uniform across a population on one stream: every
  forest cell trains on the current regime. Differentiated objectives
  need cells that select their own (doc 58 §4, Goal-0).
- Formed identity (what a node has *become*) stays a separate,
  retrospective field in the SOC table (doc 61); it is not the
  objective.
