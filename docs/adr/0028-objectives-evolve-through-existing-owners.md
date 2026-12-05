# ADR 0028: objectives evolve through existing owners

Status: accepted architectural direction, 2026-12-05; implementation pending.

## Context

O1 already generates receipt-backed research questions. Current demo question
lists, scheduler-derived hierarchy and measured role descriptions do not supply
a persistent objective dependency graph or independent cell commitments.
Doc 145 distinguishes goals, intentions, activities and competence; doc 149
requires endogenous inquiry before organizational development.

## Decision

Represent desired outcomes as versioned goals with typed, evidence-backed
relationships. Extend Activities as their durable owner in the existing Store;
link intentions to exact goal revisions. Local cognitive policies propose and
reconsider goals. Knowledge and competence owners supply versioned evidence;
ResearchService retains research admission and feedback; Scheduler retains job
dispatch; DevelopmentLoop retains comparative structural decisions. Purposes
alone governs operator-authorized purpose. No new independent controller is
introduced.

Graph development begins in O1 in core and live demo. O2 couples verified
competence, O3 comparative responsibility allocation and descendant autonomy,
and O4 cumulative qualification. New goals do not automatically create cells.
Multiple objectives may share participants, dependencies and competencies.
Observatory projects committed graph state through its existing UI, preserving
unknown provenance for legacy records. Doc 151 specifies lifecycle, contracts,
delivery slices, alternatives and acceptance requirements.

## Alternatives and consequences

- Retain a flat research queue: cheap, but cannot express shared prerequisites,
  objective revision or durable responsibility.
- Use a strict tree: readable, but duplicates cross-cutting objectives and
  competencies. Keep it only as a graph projection.
- Add a global motivational controller: centralizes decisions but duplicates
  existing owners and weakens local deliberation.

The graph adds validation, maintenance and recovery costs. Its size is not
success. Independent purpose outcomes and actual resource costs must qualify
its value against frozen objectives and the existing question policy.

Revisit Activities ownership if implementation demonstrates a concrete contract
conflict; revisit policy only with measured failure or cost evidence. This ADR
does not claim deployed behavior, passing new tests or completed O1-O4 gates.
